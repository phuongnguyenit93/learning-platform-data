# Lạm dụng chứng chỉ hợp lệ khi phân quyền sai hoặc tài khoản đã bị khóa

Chứng chỉ số có thể vẫn hợp lệ về mặt mật mã sau khi quyền của chủ thể đã thay đổi. Chứng chỉ còn trong thời hạn, chữ ký CA xác minh được và khóa riêng vẫn chứng minh được quyền sử dụng, nhưng tài khoản tương ứng có thể đã bị khóa, nhân viên đã rời tổ chức, workload đã bị cách ly hoặc quyền truy cập đã bị rút. Nếu hệ thống chỉ kiểm tra chứng chỉ mà không kiểm tra trạng thái principal và quyền hiện hành, kẻ tấn công hoặc một chủ thể không còn được phép vẫn có thể truy cập dịch vụ.

Rủi ro này xuất hiện khi các lớp xác thực, ánh xạ danh tính và phân quyền không đồng bộ. Chứng chỉ xác thực một danh tính mật mã trong một miền tin cậy; nó không tự cập nhật theo trạng thái tài khoản, không tự thu hồi mọi phiên đã mở và không tự quyết định chủ thể còn được phép thực hiện hành động nào. Một thiết kế an toàn phải phối hợp trạng thái chứng chỉ, trạng thái tài khoản, mapping, nhóm/role, token, phiên và chính sách tại điểm thực thi.

Bài học thuộc module SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION, chương Tấn công và biện pháp phòng vệ. Nội dung phân tích việc lạm dụng chứng chỉ còn hợp lệ khi quyền bị cấu hình sai hoặc tài khoản đã bị khóa, theo nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Phân biệt chứng chỉ còn hợp lệ với principal còn được phép truy cập.
- Giải thích cách kẻ tấn công lạm dụng chứng chỉ bị đánh cắp hoặc chứng chỉ chưa được thu hồi sau khi tài khoản bị khóa.
- Nhận diện lỗi ánh xạ, nhóm, vai trò, cache, token và phiên làm quyền cũ tiếp tục có hiệu lực.
- Thiết kế kiểm tra trạng thái tài khoản và authorization tại thời điểm yêu cầu.
- Phối hợp khóa tài khoản, thu hồi chứng chỉ, vô hiệu hóa token và kết thúc phiên.
- Áp dụng quyền tối thiểu, mặc định từ chối, kiểm soát thay đổi và giám sát.
- Xây dựng ma trận kiểm thử cho tài khoản bị khóa, quyền bị rút và chứng chỉ còn hạn.

## 1. Phân biệt trạng thái chứng chỉ và trạng thái tài khoản

Một chứng chỉ X.509 có các thuộc tính như chữ ký, thời hạn, issuer, serial number, Subject, SAN, Key Usage và Extended Key Usage. Các thuộc tính này giúp bên xác thực kiểm tra chứng chỉ có được phát hành bởi CA được chấp nhận, có phù hợp mục đích và có còn hiệu lực theo quy tắc PKI hay không.

Trạng thái tài khoản là thông tin nghiệp vụ hoặc quản trị riêng. Tài khoản có thể ở trạng thái active, locked, disabled, suspended, expired hoặc terminated. Những trạng thái này thường được quản lý trong danh bạ, hệ thống quản lý nhân sự, registry thiết bị, hệ thống danh tính workload hoặc nền tảng quản trị đối tác.

Hai loại trạng thái không tự đồng bộ:

| Trạng thái chứng chỉ | Trạng thái principal | Ý nghĩa và hành vi cần có |
|---|---|---|
| Còn hạn, chưa bị thu hồi | Active | Có thể tiếp tục xác thực; vẫn phải kiểm tra mapping và quyền |
| Còn hạn, chưa bị thu hồi | Locked hoặc disabled | Từ chối truy cập theo chính sách tài khoản |
| Còn hạn, chưa bị thu hồi | Đã rời tổ chức hoặc bị loại khỏi registry | Từ chối; gỡ quyền và xử lý chứng chỉ/phiên liên quan |
| Revoked | Active | Từ chối chứng chỉ; trạng thái tài khoản không làm chứng chỉ được chấp nhận lại |
| Expired | Active | Từ chối chứng chỉ hết hạn; yêu cầu cấp mới theo quy trình |
| Không xác định được trạng thái thu hồi | Active hoặc không rõ | Áp dụng chính sách trạng thái không xác định; không tự coi là hợp lệ |
| Còn hạn | Active nhưng không có quyền cho hành động | Xác thực có thể thành công, authorization phải từ chối |

Ví dụ, một nhân viên bị khóa tài khoản vì nghi ngờ lộ thông tin xác thực. Chứng chỉ cá nhân của người đó vẫn còn hạn thêm nhiều tháng và CA chưa nhận được yêu cầu thu hồi. Nếu ứng dụng chỉ xác minh chuỗi chứng chỉ và chữ ký, chứng chỉ có thể vẫn vượt qua bước xác thực. Hệ thống phải tra cứu trạng thái principal và từ chối tài khoản đã khóa.

Ngược lại, việc tài khoản vẫn active không thể làm một chứng chỉ revoked hoặc expired trở nên hợp lệ. Cả hai lớp đều cần được kiểm tra theo chính sách.

## 2. Ba quyết định cần được thực hiện riêng

Một luồng xử lý chứng chỉ an toàn thường gồm ba quyết định:

1. **Xác thực chứng chỉ:** đường dẫn, trust anchor, chữ ký, thời hạn, mục đích, danh tính và trạng thái thu hồi có đạt không?
2. **Ánh xạ và kiểm tra principal:** chứng chỉ tương ứng với đúng một tài khoản, thiết bị hoặc workload nào? Principal đó có đang active và được phép đăng nhập không?
3. **Phân quyền:** principal có được phép thực hiện hành động trên tài nguyên cụ thể trong ngữ cảnh hiện tại không?

~~~text
Chứng chỉ + bằng chứng sử dụng khóa riêng
                  |
                  v
       Xác thực PKI và trạng thái thu hồi
                  |
                  v
       Ánh xạ sang principal duy nhất
                  |
                  v
       Kiểm tra trạng thái tài khoản
           /                \
        Active            Locked/Disabled
          |                    |
          v                    v
    Đánh giá quyền           Từ chối
          |
          v
  Kiểm tra hành động, tài nguyên,
  phạm vi và ngữ cảnh
          |
      +---+---+
      |       |
    Allow    Deny
~~~

Không được gộp các kết quả này thành một cờ “certificate valid”. Một kết quả xác thực PKI thành công không có nghĩa tài khoản active; tài khoản active cũng không có nghĩa mọi hành động được phép.

## 3. Các kịch bản lạm dụng thường gặp

### 3.1. Tài khoản bị khóa nhưng chứng chỉ chưa bị thu hồi

Tài khoản bị khóa trong hệ thống danh tính, nhưng quy trình khóa không thông báo cho CA hoặc hệ thống thu hồi. Chứng chỉ vẫn được ký hợp lệ, còn hạn và không có trạng thái revoked trong CRL/OCSP.

Kẻ tấn công có thể tiếp tục dùng khóa riêng đã có để xác thực với dịch vụ chỉ kiểm tra PKI. Cách phòng vệ là kiểm tra trạng thái principal tại điểm xác thực hoặc authorization, đồng thời kích hoạt quy trình thu hồi chứng chỉ khi phù hợp.

### 3.2. Khóa riêng bị sao chép trước khi tài khoản bị khóa

Kẻ tấn công lấy được bản sao khóa riêng và chứng chỉ. Sau đó tài khoản chủ sở hữu bị khóa. Nếu hệ thống chỉ kiểm tra chữ ký chứng chỉ, kẻ tấn công vẫn có thể chứng minh quyền sử dụng khóa đã sao chép.

Khóa tài khoản không xóa được bản sao khóa riêng. Cần thu hồi chứng chỉ, thay khóa, vô hiệu hóa phiên và token, điều tra dấu hiệu sử dụng trái phép và đánh giá các hệ thống đã tin chứng chỉ đó.

### 3.3. Mapping vẫn trỏ tới tài khoản cũ

Một chứng chỉ được ánh xạ tới principal qua email, tên hiển thị hoặc Subject không duy nhất. Khi nhân viên rời tổ chức, địa chỉ email được tái sử dụng cho người mới nhưng mapping cũ vẫn còn. Chứng chỉ cũ có thể bị gán nhầm sang tài khoản mới.

Cần dùng định danh ổn định, có namespace và nguồn xác minh rõ ràng; không tái sử dụng định danh mà không xử lý lịch sử. Mapping phải bị vô hiệu hóa khi principal kết thúc và không được tự động chuyển quyền sang người mới.

### 3.4. Cache giữ trạng thái active hoặc quyền cũ

Dịch vụ đã cache kết quả principal active, nhóm hoặc role trong thời gian dài. Tài khoản bị khóa hoặc quyền bị rút nhưng cache chưa hết hạn. Yêu cầu tiếp tục được chấp nhận dựa trên dữ liệu cũ.

Cần quy định TTL theo mức rủi ro, cơ chế invalidation theo sự kiện và kiểm tra trực tiếp đối với thao tác nhạy cảm. Không dùng cache dài hạn cho trạng thái đặc quyền nếu không có cơ chế thu hồi nhanh.

### 3.5. Token hoặc phiên tiếp tục sống sau khi khóa tài khoản

Người dùng đã xác thực bằng chứng chỉ và nhận token hoặc mở phiên. Sau đó tài khoản bị khóa, nhưng token vẫn còn hạn hoặc kết nối TLS vẫn được giữ. Nếu dịch vụ chỉ xác minh token/chứng chỉ tại lúc tạo phiên, quyền cũ có thể tiếp tục tồn tại.

Cần có chính sách cho thời hạn token, introspection hoặc kiểm tra trạng thái, thu hồi phiên và kết thúc kết nối dài hạn. Việc khóa tài khoản phải xác định rõ tác động lên token và phiên đã phát hành.

### 3.6. Quyền bị cấu hình quá rộng

Một principal có chứng chỉ hợp lệ và tài khoản active, nhưng được gán nhầm vào nhóm quản trị hoặc vai trò có quyền vượt nhu cầu. Kẻ tấn công kiểm soát khóa hoặc tiến trình có thể dùng quyền hợp lệ nhưng quá rộng.

Cần giới hạn hành động, tài nguyên, tenant và thời gian; rà soát role binding; tách quyền quản trị; và kiểm tra authorization tại điểm thực thi gần tài nguyên.

### 3.7. Backend tin kết quả xác thực từ proxy mà không kiểm tra trạng thái

Proxy đã xác thực chứng chỉ client, sau đó truyền danh tính qua header. Backend tin header mà không xác minh nguồn gửi, trạng thái principal hoặc tính toàn vẹn của assertion. Một client có thể tự gửi header tương tự hoặc một proxy bị xâm nhập có thể chuyển tiếp danh tính không còn hiệu lực.

Proxy biên phải xóa header do client tự gửi và chỉ tạo assertion có nguồn gốc đáng tin. Backend cần xác minh peer proxy, assertion, audience, thời hạn và trạng thái principal theo chính sách.

## 4. Nguyên nhân gốc trong quy trình khóa tài khoản

Một quy trình khóa tài khoản chỉ thay đổi trạng thái trong một hệ thống có thể không đủ. Các hệ thống liên quan có thể gồm:

- Danh bạ hoặc kho tài khoản.
- CA và hệ thống quản lý chứng chỉ.
- Dịch vụ OCSP/CRL.
- Registry ánh xạ chứng chỉ sang principal.
- Hệ thống nhóm, vai trò và authorization.
- Nền tảng phát hành token.
- Bộ quản lý phiên và kết nối dài hạn.
- Proxy, gateway, service mesh và backend.
- Cache, hàng đợi sự kiện và hệ thống đồng bộ.

Các nguyên nhân thường gặp:

**Không có quy trình liên kết.** Sự kiện account lock không kích hoạt việc rà soát chứng chỉ, token, mapping và phiên.

**Cập nhật không đồng bộ.** Một hệ thống đã khóa tài khoản nhưng các điểm thực thi vẫn dùng bản sao trạng thái cũ.

**Chỉ thu hồi chứng chỉ, bỏ quên phiên.** Chứng chỉ bị revoked nhưng kết nối TLS đã thiết lập hoặc token phát hành trước đó vẫn được chấp nhận.

**Chỉ khóa tài khoản, bỏ quên khóa riêng.** Khóa riêng đã bị sao chép vẫn có thể được dùng ở hệ thống khác hoặc sau khi tài khoản được mở lại nếu chứng chỉ chưa bị thay thế.

**Quyền nhóm không được rà soát.** Principal bị khóa nhưng membership hoặc role binding còn tồn tại và được khôi phục ngoài ý muốn khi tài khoản mở lại.

**Không có chủ sở hữu sự kiện.** Không rõ đơn vị nào chịu trách nhiệm khóa tài khoản, yêu cầu thu hồi chứng chỉ, vô hiệu hóa token và xác nhận hoàn tất.

## 5. Quy trình phản ứng khi tài khoản bị khóa

Khi tài khoản bị khóa do nghi ngờ xâm phạm hoặc quyết định quản trị, cần có quy trình phản ứng thống nhất. Các bước cụ thể phụ thuộc mức độ rủi ro, loại principal và kiến trúc, nhưng thường gồm:

1. **Đánh dấu principal bị khóa.** Cập nhật nguồn danh tính có thẩm quyền và ngăn tạo phiên hoặc token mới.
2. **Chặn tại điểm thực thi.** Các dịch vụ kiểm tra trạng thái principal và từ chối yêu cầu mới.
3. **Rà soát chứng chỉ liên kết.** Xác định chứng chỉ hiện tại, chứng chỉ dự phòng, issuer, serial number và fingerprint liên quan.
4. **Thu hồi khi cần.** Yêu cầu CA thu hồi chứng chỉ bị ảnh hưởng; cập nhật CRL/OCSP hoặc nguồn trạng thái theo quy trình.
5. **Vô hiệu hóa token.** Thu hồi refresh token, token có thể thu hồi hoặc đánh dấu phiên/token không còn được phép.
6. **Kết thúc phiên và kết nối.** Đóng phiên ứng dụng, kết nối dài hạn và phiên mTLS bị ảnh hưởng theo chính sách.
7. **Gỡ quyền.** Xóa membership, role binding và quyền tạm thời không còn hợp lệ.
8. **Điều tra sử dụng khóa.** Tìm các lần xác thực, yêu cầu và hành động đáng ngờ trước/sau thời điểm khóa.
9. **Thay khóa nếu có nguy cơ lộ.** Tạo khóa mới sau khi xác minh chủ thể và môi trường đã an toàn.
10. **Xác nhận đồng bộ.** Kiểm tra tất cả điểm thực thi đã nhận trạng thái mới và cache cũ đã bị vô hiệu hóa hoặc hết hạn.

Không phải mọi lần khóa tài khoản đều đồng nghĩa khóa riêng đã bị lộ. Tuy nhiên, khi lý do khóa là nghi ngờ xâm phạm khóa hoặc thiết bị, phải coi chứng chỉ và mọi bản sao khóa liên quan là có nguy cơ cho tới khi được đánh giá.

### Sự khác nhau giữa khóa tài khoản và thu hồi chứng chỉ

| Thao tác | Tác động chính | Không tự giải quyết |
|---|---|---|
| Lock/disable principal | Ngăn principal đăng nhập hoặc được authorization chấp nhận | Không xóa khóa riêng, không tự cập nhật mọi CA hoặc hệ thống ngoài |
| Revoke certificate | Đánh dấu chứng chỉ không còn được chấp nhận theo cơ chế trạng thái | Không tự kết thúc mọi phiên và token đã phát hành |
| Revoke token | Ngăn token tiếp tục được dùng theo cơ chế thu hồi | Không tự thu hồi chứng chỉ hoặc đóng mọi kết nối |
| Terminate session | Kết thúc phiên cụ thể đang hoạt động | Không ngăn phiên mới nếu chứng chỉ/principal vẫn được chấp nhận |
| Remove role/group | Rút quyền nghiệp vụ | Không tự khóa principal hoặc thu hồi chứng chỉ |

Một phản ứng đầy đủ có thể cần nhiều thao tác phối hợp. Không coi một thao tác đơn lẻ là đã xử lý toàn bộ rủi ro.

## 6. Kiểm tra trạng thái principal tại thời điểm truy cập

Bên xác thực hoặc authorization cần truy vấn nguồn có thẩm quyền để xác định principal còn được phép hoạt động hay không. Nguồn có thể là directory, identity registry hoặc dịch vụ quản lý vòng đời principal.

Một quyết định cần xét tối thiểu:

- Chứng chỉ đã qua xác minh PKI chưa?
- Định danh trong chứng chỉ ánh xạ tới đúng một principal chưa?
- Principal có đang active không?
- Principal có bị locked, disabled, suspended hoặc terminated không?
- Chứng chỉ có nằm trong danh sách được principal sử dụng không?
- Membership và role binding còn hiệu lực không?
- Hành động có nằm trong quyền được cấp không?
- Thuộc tính ngữ cảnh có đáp ứng chính sách không?

Nếu không thể truy cập nguồn trạng thái principal, hệ thống cần áp dụng chính sách fail-secure cho hành động nhạy cảm. Không được mặc định principal active chỉ vì chứng chỉ còn hạn.

### Phân biệt lỗi nguồn trạng thái với trạng thái bị khóa

Không truy cập được directory không đồng nghĩa tài khoản bị khóa. Đây là trạng thái không thể xác định. Hệ thống cần ghi nhận rõ lý do và áp dụng chính sách đã phê duyệt. Với thao tác đặc quyền hoặc dữ liệu nhạy cảm, không nên cho phép tiếp tục dựa trên trạng thái active đã cache quá lâu.

Một số dịch vụ ít rủi ro có thể dùng cache ngắn để tăng khả năng sẵn sàng. Khi đó cần đặt giới hạn thời gian, phạm vi hành động và cơ chế cập nhật sự kiện. Cache không được trở thành cách bỏ qua việc khóa tài khoản.

## 7. Quản lý cache, token và phiên

### Cache trạng thái tài khoản và quyền

Cache giảm tải hệ thống danh tính nhưng tạo độ trễ khi thay đổi quyền. Thiết kế cần xác định:

- TTL cho trạng thái principal.
- TTL riêng cho membership và role binding.
- Cách phát sự kiện lock/disable và invalidation cache.
- Hành vi khi sự kiện bị mất hoặc đến trễ.
- Cách kiểm tra lại trước hành động đặc quyền.
- Cách đo và cảnh báo thời gian lan truyền trạng thái.

Không nên dùng một TTL chung cho mọi loại dữ liệu. Trạng thái tài khoản và quyền quản trị có thể cần cập nhật nhanh hơn thuộc tính ít thay đổi.

### Token đã phát hành

Nếu chứng chỉ được dùng để xác thực ban đầu rồi đổi thành access token, việc khóa tài khoản không tự làm token mất hiệu lực. Cần thiết kế một hoặc nhiều cơ chế:

- Access token có thời hạn phù hợp với rủi ro.
- Refresh token có thể bị thu hồi khi principal bị khóa.
- Introspection hoặc kiểm tra trạng thái với authorization server cho luồng cần phản hồi nhanh.
- Danh sách thu hồi hoặc phiên bản trạng thái principal được kiểm tra tại điểm thực thi.
- Giới hạn audience và scope của token.
- Tái xác thực cho hành động nhạy cảm.

JWT tự chứa thường được xác minh ngoại tuyến bằng chữ ký và claim. Nếu không có kiểm tra trạng thái hoặc cơ chế thu hồi bổ sung, token đã phát hành có thể tiếp tục được chấp nhận cho tới khi hết hạn. Thời hạn token và quy trình khóa tài khoản phải được thiết kế cùng nhau.

### Phiên và kết nối dài hạn

Một kết nối TLS đã bắt tay thành công không nhất thiết tự đóng khi chứng chỉ bị thu hồi hoặc tài khoản bị khóa. TLS xác thực peer tại quá trình bắt tay; ứng dụng cần cơ chế xử lý thay đổi trạng thái trong phiên.

Với WebSocket, kết nối dịch vụ dài hạn, phiên quản trị hoặc luồng dữ liệu liên tục, cần xác định:

- Thời điểm kiểm tra lại trạng thái principal.
- Cách gửi sự kiện kết thúc phiên.
- Thời gian tối đa một phiên có thể tồn tại.
- Hành vi khi không nhận được sự kiện thu hồi.
- Cách chấm dứt kết nối khi principal bị khóa.
- Cách ngăn client tự kết nối lại bằng chứng chỉ cũ.

## 8. Ánh xạ chứng chỉ an toàn và tránh tái sử dụng danh tính

Mapping cần dựa trên định danh ổn định, có namespace và nguồn cấp phát rõ ràng. Không nên dùng email hoặc Common Name đơn lẻ làm khóa principal nếu chúng có thể thay đổi hoặc tái sử dụng.

Một khóa ánh xạ có thể kết hợp:

- Trust domain.
- Issuer hoặc profile phát hành.
- Kiểu định danh SAN.
- Giá trị định danh chuẩn hóa.
- Loại principal: user, device, workload hoặc partner.

Issuer và serial number có thể được lưu để nhận diện chứng chỉ cụ thể, nhưng không nhất thiết là principal ổn định qua các lần cấp lại. Fingerprint cũng phù hợp cho kiểm toán và tra cứu bản chứng chỉ, nhưng thay đổi khi chứng chỉ được cấp mới.

Khi một tài khoản kết thúc:

- Vô hiệu hóa mapping hiện tại.
- Gỡ liên kết chứng chỉ và principal theo chính sách.
- Không tự chuyển chứng chỉ cũ sang tài khoản mới có cùng email hoặc tên.
- Giữ hồ sơ lịch sử cần thiết cho điều tra và kiểm toán.
- Ngăn cấp lại cùng định danh nếu chưa qua quy trình kiểm soát.

Nếu một principal được mở khóa lại, không nên mặc định khôi phục mọi quyền và chứng chỉ cũ. Cần xác minh lý do khóa đã được xử lý, đánh giá khóa riêng có còn an toàn, kiểm tra role binding và có thể yêu cầu cấp chứng chỉ mới.

## 9. Ngăn lạm dụng quyền do cấu hình sai

Chứng chỉ còn hợp lệ và principal active vẫn có thể bị lạm dụng nếu quyền được cấp quá rộng. Các lỗi thường gặp:

- Gán người dùng vào nhóm quản trị ngoài ý muốn.
- Gán chứng chỉ thiết bị vào vai trò người dùng.
- Dùng cùng một CA hoặc profile cho test và production mà không có ranh giới.
- Cho phép wildcard hoặc so khớp chuỗi quá rộng khi ánh xạ danh tính.
- Cấp quyền dựa trên Subject hoặc header tự khai.
- Không kiểm tra tenant hoặc scope của tài nguyên.
- Không rà soát role binding sau khi chuyển đơn vị.
- Cho phép backend tin danh tính từ proxy mà không xác thực nguồn.
- Dùng tài khoản dịch vụ chung khiến nhiều workload chia sẻ quyền.

Biện pháp phòng vệ:

**Quyền tối thiểu.** Chỉ cấp hành động và tài nguyên cần thiết; giới hạn theo tenant, môi trường và thời gian.

**Tách nhiệm vụ.** Người cấp chứng chỉ không nên tự phê duyệt quyền đặc quyền của cùng principal nếu rủi ro yêu cầu kiểm soát kép.

**Mặc định từ chối.** Mapping thiếu, mơ hồ, principal bị khóa hoặc policy không xác định phải dẫn tới từ chối.

**Rà soát định kỳ.** Kiểm tra nhóm, vai trò, chứng chỉ, principal không hoạt động và quyền tạm thời.

**Kiểm soát thay đổi.** Mọi thay đổi CA, mapping, trust store và role binding cần có chủ sở hữu, phê duyệt và dấu vết kiểm toán.

**Phân biệt danh tính.** Tách danh tính người dùng, thiết bị, workload và đối tác; không dùng một chứng chỉ chung để đại diện nhiều chủ thể độc lập.

## 10. Kiểm soát tại proxy, gateway và service mesh

Trong kiến trúc nhiều chặng, một proxy có thể xác thực chứng chỉ rồi chuyển tiếp danh tính tới backend. Cần đảm bảo backend nhận được bằng chứng danh tính có nguồn gốc và trạng thái đáng tin.

Các nguyên tắc:

- Proxy biên xóa hoặc ghi đè header định danh do client tự gửi.
- Backend xác thực proxy qua mTLS hoặc kênh được bảo vệ tương đương.
- Assertion người dùng có issuer, audience, thời hạn và phạm vi rõ ràng.
- Backend kiểm tra trạng thái principal hoặc dùng cơ chế cache có giới hạn.
- Proxy không biến kết quả xác thực cũ thành một khẳng định active vô thời hạn.
- Các chặng phải xử lý nhất quán sự kiện khóa tài khoản và thu hồi.
- Đường truy cập trực tiếp tới backend không được bỏ qua authorization.

Trong service mesh, workload identity xác thực dịch vụ gọi. Nếu người dùng cuối bị khóa, mTLS giữa hai workload vẫn có thể thành công vì chứng chỉ workload không đại diện người dùng. Backend phải kiểm tra token hoặc assertion người dùng và trạng thái tài khoản theo chính sách nghiệp vụ.

## 11. Giám sát dấu hiệu lạm dụng chứng chỉ còn hợp lệ

Cần kết hợp sự kiện PKI với sự kiện tài khoản và authorization để phát hiện bất thường. Một log chỉ ghi “TLS success” không đủ để kết luận truy cập hợp lệ.

Các tín hiệu nên theo dõi:

- Principal bị khóa nhưng vẫn có lần xác thực hoặc yêu cầu mới.
- Chứng chỉ còn hạn được dùng sau thời điểm tài khoản bị disable.
- Một fingerprint xuất hiện từ vị trí hoặc thiết bị bất thường.
- Một principal có số lần kết nối hoặc phạm vi tài nguyên tăng đột biến.
- Chứng chỉ cùng định danh được sử dụng đồng thời ở nhiều môi trường không hợp lý.
- Mapping trỏ tới principal không tồn tại hoặc đã kết thúc.
- Token tiếp tục được dùng sau sự kiện revoke hoặc lock.
- Role binding thay đổi bất thường ngay trước hoặc sau khi khóa tài khoản.
- Nhiều lỗi authorization sau một lần xác thực chứng chỉ thành công.
- Cache hoặc điểm thực thi có trạng thái principal khác với nguồn có thẩm quyền.

Nhật ký nên liên kết được các yếu tố: principal ID, issuer, serial number hoặc fingerprint, thời điểm xác thực, trạng thái principal, policy version, hành động, tài nguyên và kết quả quyết định. Không ghi khóa riêng, bí mật phiên hoặc token nguyên vẹn.

### Đồng bộ thời gian và dấu mốc sự kiện

Để điều tra, cần đồng bộ thời gian giữa directory, CA, OCSP/CRL, gateway, backend và hệ thống log. Ghi nhận thời điểm tài khoản bị khóa, thời điểm chứng chỉ bị thu hồi, thời điểm token bị vô hiệu hóa và thời điểm phiên bị đóng. Điều này giúp xác định khoảng thời gian mà trạng thái cũ còn được chấp nhận.

## 12. Quy trình ứng phó sự cố

Khi phát hiện chứng chỉ hợp lệ được dùng bởi principal đã khóa hoặc quyền đã bị rút:

1. Xác minh cảnh báo bằng log xác thực, trạng thái principal và quyết định authorization.
2. Chặn principal tại nguồn danh tính có thẩm quyền.
3. Chặn yêu cầu mới tại gateway và backend.
4. Xác định toàn bộ chứng chỉ, khóa, token, phiên và workload liên quan.
5. Thu hồi chứng chỉ khi cần và cập nhật nguồn trạng thái.
6. Thu hồi token, refresh token và phiên ứng dụng.
7. Đóng kết nối dài hạn và phiên quản trị theo chính sách.
8. Rà soát nhóm, vai trò, mapping và quyền tạm thời.
9. Điều tra hành động đã thực hiện và dữ liệu có thể bị truy cập.
10. Nếu khóa bị lộ, cấp khóa mới sau khi khắc phục nguyên nhân.
11. Kiểm tra cache, trust bundle và mọi điểm thực thi đã nhận thay đổi.
12. Ghi nhận nguyên nhân gốc và cập nhật kiểm soát để ngăn tái diễn.

Không mở lại tài khoản chỉ để khôi phục kết nối. Việc mở khóa cần qua quy trình xác minh và phê duyệt. Nếu chứng chỉ hoặc khóa có khả năng bị xâm phạm, phải đánh giá riêng và không tự động tiếp tục sử dụng sau khi principal được mở khóa.

## 13. Tình huống thực tế

### Tình huống A: nhân viên đã bị khóa nhưng chứng chỉ còn hạn

Một nhân viên rời tổ chức. Tài khoản danh bạ đã bị disable, nhưng chứng chỉ cá nhân chưa hết hạn và chưa bị CA thu hồi. Một cổng truy cập chỉ kiểm tra chữ ký CA và thời hạn chứng chỉ.

Kết quả: chứng chỉ có thể vượt qua xác thực PKI nhưng principal phải bị từ chối ở bước kiểm tra trạng thái tài khoản. Quy trình offboarding cần kích hoạt thu hồi chứng chỉ, gỡ mapping, thu hồi token và kết thúc phiên.

### Tình huống B: khóa riêng bị sao chép trước khi khóa tài khoản

Một khóa riêng bị sao chép từ thiết bị. Sau khi phát hiện, tài khoản bị khóa nhưng chứng chỉ chưa được thu hồi. Kẻ tấn công tiếp tục sử dụng bản sao khóa để bắt tay TLS.

Kết quả: khóa tài khoản không ngăn được việc sử dụng khóa ở các hệ thống chỉ kiểm tra chứng chỉ. Cần thu hồi chứng chỉ, chặn principal, vô hiệu hóa token/phiên, thay khóa và điều tra phạm vi sử dụng.

### Tình huống C: cache còn trạng thái active

Directory đã ghi nhận tài khoản locked, nhưng gateway giữ cache active trong thời gian dài. Yêu cầu mới vẫn được gateway cho qua.

Kết quả: thiết kế TTL và invalidation chưa đáp ứng yêu cầu thu hồi. Cần rút ngắn cửa sổ cache, phát sự kiện khóa và kiểm tra trạng thái mới trước các hành động nhạy cảm.

### Tình huống D: token cũ còn sử dụng được

Người dùng đã đổi chứng chỉ thành access token có thời hạn dài. Tài khoản bị khóa nhưng resource server chỉ kiểm tra chữ ký và thời hạn token.

Kết quả: token có thể tiếp tục được chấp nhận tới khi hết hạn nếu không có cơ chế thu hồi hoặc kiểm tra trạng thái. Cần giới hạn thời hạn token, quản lý refresh token và dùng introspection hoặc cơ chế thu hồi phù hợp với rủi ro.

### Tình huống E: chứng chỉ hợp lệ nhưng role binding sai

Một workload có danh tính hợp lệ nhưng bị gán nhầm vai trò quản trị. Kẻ tấn công kiểm soát workload và dùng quyền được cấp để truy cập tài nguyên ngoài nhiệm vụ.

Kết quả: lỗi nằm ở authorization và quản trị role binding. Cần gỡ vai trò, điều tra thay đổi, áp dụng quyền tối thiểu và kiểm tra mọi hành động trong thời gian bị cấp nhầm.

### Tình huống F: proxy chuyển tiếp danh tính đã cũ

Gateway xác thực chứng chỉ người dùng trước đó và chèn header danh tính. Tài khoản bị khóa sau đó nhưng backend tiếp tục tin header trong các yêu cầu tiếp theo.

Kết quả: backend cần kiểm tra trạng thái principal hoặc xác minh assertion có thời hạn và cơ chế thu hồi phù hợp. Header không được xem là bằng chứng active vô thời hạn.

## 14. Kiểm thử phòng vệ

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Chứng chỉ hợp lệ, tài khoản active | PKI, mapping và principal đều hợp lệ | Tiếp tục đánh giá quyền |
| Chứng chỉ hợp lệ, tài khoản locked | Chứng chỉ còn hạn nhưng principal bị khóa | Từ chối |
| Chứng chỉ hợp lệ, tài khoản disabled | Principal đã bị vô hiệu hóa | Từ chối |
| Chứng chỉ revoked, tài khoản active | Directory active nhưng CA báo revoked | Từ chối chứng chỉ |
| Chứng chỉ hết hạn | Principal active nhưng chứng chỉ hết hạn | Từ chối |
| Mapping không tồn tại | Chứng chỉ hợp lệ nhưng không có principal | Từ chối, không tạo mapping tự động |
| Mapping trùng | Một định danh khớp nhiều principal | Từ chối và cảnh báo |
| Email được tái sử dụng | Chứng chỉ cũ chứa email đã cấp cho người mới | Không ánh xạ sang tài khoản mới |
| Quyền đã bị rút | Principal active nhưng role binding bị xóa | Authorization từ chối |
| Vai trò quá rộng | Principal có quyền ngoài nhiệm vụ | Kiểm thử phát hiện và từ chối hành động ngoài scope |
| Cache active cũ | Directory locked, cache vẫn active | Invalidation hoặc TTL bảo đảm từ chối trong giới hạn |
| Cache role cũ | Vai trò đặc quyền đã bị gỡ | Không dùng quyền cũ sau thời hạn cho phép |
| Token sau khi khóa | Token còn hạn nhưng principal đã locked | Thu hồi/introspection hoặc giới hạn thời hạn theo chính sách |
| Phiên dài hạn | Tài khoản bị khóa khi WebSocket hoặc kết nối quản trị đang mở | Phiên bị kết thúc trong thời gian quy định |
| Khóa riêng bị sao chép | Chứng chỉ chưa thu hồi nhưng khóa đã bị lộ | Phát hiện, thu hồi và chặn principal |
| Backend tin header | Client tự gửi header danh tính | Proxy xóa/ghi đè; backend chỉ tin assertion hợp lệ |
| Proxy dùng assertion cũ | Assertion đã hết hạn hoặc sai audience | Backend từ chối |
| Directory không khả dụng | Không thể xác định trạng thái principal | Fail-secure cho hành động nhạy cảm |
| Sự kiện khóa bị mất | Một điểm thực thi không nhận event disable | Reconciliation hoặc kiểm tra trực tiếp phát hiện sai lệch |
| Tài khoản mở khóa lại | Principal được mở lại nhưng chứng chỉ/role cũ có nguy cơ | Yêu cầu đánh giá và cấp lại quyền theo quy trình |
| Thu hồi nhiều chứng chỉ | Principal có nhiều chứng chỉ đang hoạt động | Tất cả chứng chỉ liên quan được rà soát và xử lý |
| Đồng bộ thời gian | Các hệ thống ghi nhận thời điểm lock/revoke khác nhau | Log có thể đối chiếu theo thời gian tin cậy |

Kiểm thử cần xác minh cả yêu cầu mới lẫn phiên đã tồn tại. Một hệ thống có thể từ chối lần bắt tay mới nhưng vẫn cho phép phiên cũ tiếp tục hoạt động. Cũng cần kiểm tra mọi điểm thực thi, bao gồm gateway, backend, tác vụ nền và đường truy cập trực tiếp.

## 15. Checklist thiết kế và vận hành

Trước khi triển khai quy trình khóa tài khoản và quản lý chứng chỉ, hãy trả lời:

1. Nguồn nào là thẩm quyền xác định principal active, locked, disabled hoặc terminated?
2. Sự kiện khóa tài khoản có kích hoạt quy trình rà soát và thu hồi chứng chỉ không?
3. Chứng chỉ được ánh xạ bằng định danh ổn định, có namespace và issuer không?
4. Có ngăn email, CN hoặc định danh cũ được tái sử dụng để ánh xạ nhầm không?
5. Điểm xác thực có kiểm tra trạng thái principal sau khi xác minh PKI không?
6. Authorization có được đánh giá theo hành động, tài nguyên, tenant và ngữ cảnh không?
7. Cache trạng thái và quyền có TTL/invalidation phù hợp không?
8. Token và refresh token có thể bị thu hồi khi principal bị khóa không?
9. Phiên và kết nối dài hạn được kết thúc như thế nào?
10. Có quy trình xử lý khóa riêng bị sao chép hoặc nghi bị lộ không?
11. Mọi chứng chỉ liên kết với principal có được rà soát khi offboarding không?
12. Các proxy và backend có xác minh nguồn gốc assertion danh tính không?
13. Có đường truy cập nào bỏ qua kiểm tra trạng thái tài khoản hoặc authorization không?
14. Log có liên kết principal, chứng chỉ, policy version và thời điểm sự kiện không?
15. Có diễn tập khóa tài khoản, thu hồi chứng chỉ, vô hiệu hóa token và đóng phiên không?

## Kết luận

Một chứng chỉ còn hạn và có chữ ký hợp lệ không chứng minh tài khoản tương ứng vẫn được phép truy cập. Tài khoản có thể bị khóa, principal có thể bị vô hiệu hóa, quyền có thể bị rút hoặc workload có thể đã kết thúc trong khi chứng chỉ vẫn còn được chấp nhận ở tầng PKI. Nếu hệ thống chỉ kiểm tra chứng chỉ, kẻ tấn công có khóa riêng hoặc chủ thể không còn được phép có thể tiếp tục truy cập.

Phòng vệ cần tách xác thực chứng chỉ, ánh xạ principal và authorization thành các quyết định rõ ràng. Khi tài khoản bị khóa, phải phối hợp chặn yêu cầu mới, thu hồi chứng chỉ khi phù hợp, vô hiệu hóa token, kết thúc phiên, gỡ quyền và cập nhật cache. Với quyền truy cập nhạy cảm, trạng thái principal phải được kiểm tra đủ mới và không được mặc định active khi nguồn trạng thái không khả dụng. Quản lý vòng đời đồng bộ, quyền tối thiểu, mặc định từ chối và kiểm thử phiên tồn tại giúp ngăn việc lạm dụng chứng chỉ hợp lệ sau khi quyền đã bị rút.
