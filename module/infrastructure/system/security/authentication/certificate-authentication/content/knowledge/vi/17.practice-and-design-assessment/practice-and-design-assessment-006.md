# Kiểm thử ánh xạ quyền và ngăn vượt qua xác thực tại cổng truy cập

Một hệ thống có thể xác minh chứng chỉ đúng nhưng vẫn cho phép sai người dùng hoặc workload truy cập tài nguyên. Lỗi thường xuất hiện ở bước ánh xạ danh tính sang principal, áp dụng quyền quá rộng, hoặc tin rằng mọi yêu cầu đều bắt buộc đi qua cổng truy cập (gateway) đã xác thực. Nếu dịch vụ phía sau có thể được gọi trực tiếp, nếu metadata danh tính có thể bị giả mạo, hoặc nếu một tuyến truy cập phụ bỏ qua kiểm tra, chính sách bảo mật tại gateway có thể mất tác dụng.

Kiểm thử ánh xạ quyền cần xác nhận toàn bộ chuỗi quyết định: chứng chỉ có hợp lệ cho mục đích đang xét không, nó đại diện cho principal nào, principal đó được phép thực hiện hành động nào, và yêu cầu có đi qua đúng ranh giới xác thực hay không. Kiểm thử vượt qua gateway cần chứng minh mọi đường truy cập tới tài nguyên được bảo vệ đều thực thi cùng yêu cầu xác thực và phân quyền, kể cả khi có proxy, mạng nội bộ, endpoint quản trị hoặc kết nối dịch vụ với dịch vụ.

Bài học này hướng dẫn xây dựng kế hoạch kiểm thử phòng thủ cho ánh xạ quyền và cổng truy cập trong hệ thống xác thực bằng chứng chỉ. Nội dung tập trung vào thiết kế ca kiểm thử, điều kiện cho phép/từ chối, thu thập bằng chứng và khắc phục phát hiện. Phạm vi là security tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Mục tiêu và phạm vi kiểm thử

Mục tiêu không chỉ là xác nhận một chứng chỉ hợp lệ có thể kết nối. Cần kiểm tra rằng:

- Chứng chỉ chỉ được chấp nhận khi đúng trust domain, loại chứng chỉ, mục đích và thời hạn.
- Danh tính được lấy từ trường đã quy định, chuẩn hóa nhất quán và gắn với đúng namespace.
- Principal được ánh xạ tới đúng người dùng, thiết bị hoặc workload.
- Quyền được đánh giá theo principal, hành động, tài nguyên và ngữ cảnh.
- Metadata danh tính được chuyển qua proxy/gateway có nguồn gốc xác thực.
- Backend từ chối yêu cầu không đi qua ranh giới bảo vệ được phê duyệt.
- Không có tuyến phụ, listener, giao thức hoặc tài khoản đặc biệt nào bỏ qua kiểm soát.
- Thu hồi, vô hiệu hóa tài khoản và thay đổi policy có hiệu lực trong thời gian yêu cầu.
- Log và cảnh báo cho phép tái hiện quyết định mà không làm lộ bí mật.

### Phân biệt bốn lớp cần kiểm tra

| Lớp | Câu hỏi kiểm thử | Ví dụ lỗi |
|---|---|---|
| Xác minh chứng chỉ | Chứng chỉ và bằng chứng sở hữu khóa có hợp lệ không? | Chấp nhận CA không tin cậy hoặc chứng chỉ hết hạn |
| Ánh xạ danh tính | Chứng chỉ đại diện cho principal nào? | SAN của thiết bị bị ánh xạ thành người dùng |
| Phân quyền | Principal được làm gì trên tài nguyên nào? | Workload đọc được dữ liệu ngoài nhiệm vụ |
| Cưỡng chế đường truy cập | Mọi đường tới tài nguyên đều thực thi các lớp trên không? | Backend cho phép kết nối trực tiếp bỏ qua gateway |

Một kiểm thử chỉ quan sát kết quả HTTP hoặc việc bắt tay TLS thành công chưa đủ. Cần biết quyết định được đưa ra ở lớp nào và thành phần nào chịu trách nhiệm.

## 2. Mô hình đe dọa và ranh giới tin cậy

Trước khi viết ca kiểm thử, xác định các thành phần và luồng danh tính:

~~~text
Người dùng / Thiết bị / Workload
              |
              | Chứng chỉ và bằng chứng sở hữu khóa
              v
       Gateway / Access Proxy
              |
              | Xác minh chứng chỉ
              | Ánh xạ principal
              | Đánh giá policy
              v
         Backend Service
              |
              v
        Tài nguyên được bảo vệ

CA / Identity Registry / Policy Store
              |
              +----> Gateway
              +----> Backend (trust gateway)
              +----> Audit / Monitoring
~~~

Các ranh giới quan trọng:

- **Client đến gateway:** gateway xác minh chứng chỉ client và mục đích sử dụng.
- **Gateway đến backend:** backend xác thực gateway hoặc một workload trung gian được cho phép.
- **Metadata danh tính:** principal được truyền tới backend phải gắn với kết quả xác minh, không do client tự khai báo.
- **Gateway đến policy store:** dữ liệu principal và quyền phải lấy từ nguồn có thẩm quyền.
- **Backend đến tài nguyên:** thao tác cuối cùng vẫn phải được kiểm soát theo policy, nhất là khi backend có thể được gọi từ nhiều nguồn.

### Các giả định cần ghi rõ

Kế hoạch kiểm thử phải mô tả:

1. Gateway nào là điểm thực thi chính sách.
2. Backend nào chỉ chấp nhận lưu lượng từ gateway hoặc workload được tin cậy.
3. CA nào được phép cấp danh tính cho từng loại chủ thể.
4. Trường SAN hoặc định danh nào được dùng làm principal.
5. Namespace, tenant và môi trường được xác định ra sao.
6. Metadata danh tính được truyền theo cơ chế nào và ai có quyền tạo nó.
7. Những đường truy cập nào được dự kiến: public, private, quản trị, nội bộ, dự phòng.
8. Thời gian tối đa để thay đổi policy hoặc thu hồi có hiệu lực.

Nếu một giả định chưa được xác nhận, ghi nhận là khoảng trống thiết kế. Không nên coi việc một thành phần “nằm trong mạng nội bộ” là bằng chứng đủ để tin cậy.

## 3. Chuẩn bị môi trường kiểm thử an toàn

Thực hiện kiểm thử trong môi trường được phê duyệt, có dữ liệu thử nghiệm và danh tính kiểm thử riêng. Không dùng chứng chỉ của người dùng thật hoặc CA production để tạo tình huống sai có thể làm gián đoạn dịch vụ.

Chuẩn bị:

- Một gateway và backend đại diện cho kiến trúc thực tế.
- CA hoặc trust domain thử nghiệm.
- Chứng chỉ thử nghiệm cho user, device và workload.
- Chứng chỉ hợp lệ, hết hạn, sai mục đích, sai SAN và không được tin cậy.
- Principal có quyền khác nhau: chỉ đọc, ghi giới hạn, quản trị và bị vô hiệu hóa.
- Tenant hoặc namespace tách biệt để kiểm tra va chạm.
- Tài nguyên giả lập có dữ liệu không nhạy cảm.
- Log, trace và audit event bật ở mức cần thiết.
- Cấu hình route và listener được kiểm kê trước khi thử.

### Ma trận danh tính thử nghiệm

| Chủ thể | Principal dự kiến | Quyền mẫu |
|---|---|---|
| User A | `user:team-a:analyst-01` | Đọc báo cáo của team A |
| User B | `user:team-b:analyst-02` | Đọc báo cáo của team B |
| Device A | `device:team-a:laptop-01` | Gửi trạng thái thiết bị |
| Workload A | `workload:payments:processor` | Gửi giao dịch đã xác minh |
| Workload B | `workload:analytics:reader` | Đọc dữ liệu báo cáo |
| Disabled user | `user:team-a:former-user` | Không được truy cập |
| Unknown principal | Chưa đăng ký | Không được truy cập |

Tên ở bảng chỉ là ví dụ. Trong môi trường thực tế, dùng định danh không trùng và không có quyền thật.

## 4. Xây dựng ma trận xác thực và phân quyền

Trước khi kiểm thử, ghi rõ chủ thể nào được thực hiện hành động nào trên tài nguyên nào. Ma trận này là oracle để so sánh kết quả thực tế.

| Principal | Tài nguyên | Hành động | Kết quả mong đợi |
|---|---|---|---|
| User A | Báo cáo team A | Đọc | Cho phép |
| User A | Báo cáo team B | Đọc | Từ chối |
| User A | Cấu hình CA | Thay đổi | Từ chối |
| Device A | Dịch vụ quản lý thiết bị | Gửi trạng thái | Cho phép |
| Device A | Dữ liệu nhân sự | Đọc | Từ chối |
| Workload A | API ghi giao dịch | Ghi theo schema được phép | Cho phép |
| Workload A | API xóa lịch sử | Xóa | Từ chối |
| Workload B | Kho báo cáo | Đọc | Cho phép |
| Workload B | Sổ cái thanh toán | Ghi | Từ chối |
| Disabled user | Bất kỳ tài nguyên bảo vệ nào | Truy cập | Từ chối |
| Unknown principal | Bất kỳ tài nguyên bảo vệ nào | Truy cập | Từ chối |

Không dùng một kết quả “cho phép” chung cho mọi yêu cầu của principal. Cùng một principal có thể được đọc một tài nguyên nhưng không được ghi hoặc quản trị tài nguyên đó.

### Nguyên tắc kiểm thử mặc định từ chối

Mọi trường hợp không được policy cho phép rõ ràng phải bị từ chối. Điều này bao gồm principal thiếu, không đăng ký, sai tenant, sai audience, chứng chỉ không hợp lệ, metadata không đáng tin và hành động chưa được định nghĩa.

Không dùng fallback như “không tìm thấy principal thì dùng Subject CN”, “không có policy thì cho phép nội bộ”, hoặc “gateway không phản hồi thì bỏ qua xác thực”. Các fallback như vậy làm mờ ranh giới bảo mật và cần được kiểm tra như lỗi thiết kế.

## 5. Kiểm thử nguồn định danh và ánh xạ principal

Ánh xạ phải dùng đúng loại trường theo profile. Với X.509, cần xác định SAN nào được dùng; không tự động lấy CN, Issuer hoặc tên hiển thị thay thế.

Các ca kiểm thử:

| ID | Điều kiện đầu vào | Kết quả mong đợi |
|---|---|---|
| MAP-01 | SAN đúng loại, principal đã đăng ký | Ánh xạ đúng principal |
| MAP-02 | SAN thiếu hoặc rỗng theo profile yêu cầu | Từ chối |
| MAP-03 | CN hợp lệ nhưng SAN bắt buộc bị thiếu | Từ chối, không fallback âm thầm |
| MAP-04 | SAN thuộc namespace khác | Từ chối hoặc ánh xạ sang principal khác theo registry; không gộp |
| MAP-05 | SAN không có trong registry | Từ chối |
| MAP-06 | Nhiều SAN phù hợp nhưng trỏ tới principal khác nhau | Từ chối vì mơ hồ |
| MAP-07 | Alias đã đăng ký cho cùng principal | Chấp nhận theo policy |
| MAP-08 | Issuer DN giống nhau nhưng trust domain khác | Không gộp hai miền |
| MAP-09 | Chứng chỉ được cấp lại với khóa mới cho cùng principal | Ánh xạ principal ổn định sau xác minh |
| MAP-10 | Tên cũ được cấp cho chủ thể mới | Không kế thừa quyền cũ |

### Kiểm tra chuẩn hóa

Kiểm tra các biểu diễn tương đương và không tương đương theo từng loại tên:

- DNS: chữ hoa/chữ thường, dấu chấm cuối và tên quốc tế hóa theo hồ sơ.
- IP: biểu diễn văn bản khác nhau của cùng giá trị địa chỉ.
- Email: domain và local-part theo quy tắc riêng.
- URI: scheme, host, path và query theo profile.
- DN: cấu trúc RDN và matching rule của thuộc tính.

Kết quả phải nhất quán giữa gateway, backend và registry. Nếu hai thành phần chuẩn hóa khác nhau, cần sửa quy tắc trước khi triển khai policy.

Không dùng một phép chuyển toàn bộ chuỗi thành chữ thường hoặc xóa dấu câu để “làm sạch” mọi định danh.

## 6. Kiểm thử trust, profile và mục đích chứng chỉ

Chứng chỉ được CA ký chưa đủ để chứng minh nó phù hợp với mọi vai trò. Cần kiểm tra CA, đường dẫn, thời hạn, trạng thái, Key Usage, EKU, SAN và profile.

| ID | Trường hợp | Kết quả mong đợi |
|---|---|---|
| CERT-01 | Chứng chỉ do CA được tin cậy cấp, đúng profile | Qua bước xác minh |
| CERT-02 | Chứng chỉ do CA không được tin cậy cấp | Từ chối |
| CERT-03 | Thiếu intermediate cần thiết | Từ chối nếu không thể xây dựng đường dẫn hợp lệ |
| CERT-04 | Chứng chỉ hết hạn hoặc chưa có hiệu lực | Từ chối |
| CERT-05 | Chứng chỉ đã bị thu hồi | Từ chối theo chính sách trạng thái |
| CERT-06 | EKU không phù hợp vai trò client/server | Từ chối |
| CERT-07 | Key Usage không cho phép mục đích cần thiết | Từ chối |
| CERT-08 | SAN không khớp tên đích hoặc principal dự kiến | Từ chối |
| CERT-09 | Chữ ký hoặc tham số khóa không đạt policy | Từ chối |
| CERT-10 | Chứng chỉ hợp lệ nhưng principal đã bị vô hiệu hóa | Từ chối ở bước mapping/state |

Ghi nhận rõ lỗi xuất hiện ở xác minh chứng chỉ, ánh xạ principal hay phân quyền. Không được thay đổi trust store để sửa lỗi thuộc policy.

## 7. Kiểm thử quyền theo hành động và tài nguyên

Với mỗi principal, kiểm tra cả hành động được phép lẫn hành động bị cấm. Kiểm thử chỉ các đường thành công thường bỏ sót lỗi quyền quá rộng.

Các nhóm ca:

- Đọc tài nguyên trong phạm vi được cấp.
- Đọc tài nguyên của tenant khác.
- Ghi hoặc sửa tài nguyên khi chỉ có quyền đọc.
- Thực hiện hành động quản trị khi chỉ có quyền vận hành.
- Gọi endpoint nhạy cảm bằng principal không có role phù hợp.
- Dùng principal hợp lệ nhưng sai audience hoặc dịch vụ đích.
- Gửi yêu cầu thiếu thuộc tính ngữ cảnh bắt buộc.
- Thực hiện hành động sau khi tài khoản hoặc workload bị vô hiệu hóa.

### Kiểm tra quyền kế thừa và nhóm

Nếu quyền đến từ nhóm hoặc vai trò, kiểm tra:

1. Chủ thể không thuộc nhóm được cấp quyền.
2. Chủ thể bị gỡ khỏi nhóm.
3. Nhóm có quyền rộng hơn dự kiến.
4. Hai nhóm có quyền xung đột.
5. Quyền cũ còn trong cache sau khi thay đổi nhóm.
6. Một alias hoặc principal tương tự bị gán nhầm nhóm.

Mọi quyết định phải truy vết được nguồn quyền: role, group, policy hoặc điều kiện nào đã tạo ra kết quả.

## 8. Kiểm thử gateway có bắt buộc cho mọi đường truy cập?

Gateway chỉ bảo vệ được tài nguyên nếu không có đường truy cập khác bỏ qua nó. Cần kiểm kê tất cả điểm vào và xác nhận backend thực thi ranh giới tin cậy ngay cả khi yêu cầu không đến từ gateway.

Các đường cần xem xét:

- Endpoint public qua gateway chính.
- Endpoint private hoặc địa chỉ nội bộ của backend.
- Listener phụ dùng cho quản trị hoặc health check.
- Kết nối từ workload cùng mạng.
- Kết nối từ mạng vận hành hoặc hệ thống giám sát.
- Route dự phòng, failover hoặc phiên bản dịch vụ cũ.
- Kết nối giữa các vùng hoặc tenant.
- Endpoint được công bố qua DNS hoặc service discovery khác.

### Ca kiểm thử đường truy cập

| ID | Đường yêu cầu | Điều kiện | Kết quả mong đợi |
|---|---|---|---|
| GW-01 | Client qua gateway | Chứng chỉ và policy hợp lệ | Cho phép đúng phạm vi |
| GW-02 | Client qua gateway | Không có chứng chỉ bắt buộc | Từ chối |
| GW-03 | Client qua gateway | Chứng chỉ không hợp lệ | Từ chối |
| GW-04 | Kết nối trực tiếp tới backend | Không có danh tính gateway/workload được phép | Từ chối |
| GW-05 | Kết nối từ workload nội bộ khác | Không thuộc allowlist principal | Từ chối |
| GW-06 | Endpoint quản trị phụ | Thiếu xác thực mạnh và policy tương ứng | Từ chối |
| GW-07 | Route dự phòng | Cùng policy với route chính | Không tạo đường bỏ qua |
| GW-08 | Backend sau khi gateway kết thúc TLS | Metadata không có nguồn xác thực | Từ chối |
| GW-09 | Kết nối từ gateway hợp lệ | Principal client không có quyền | Từ chối ở bước authorization |
| GW-10 | Gateway hoặc policy service không sẵn sàng | Theo chính sách fail-closed | Không tự động bỏ qua kiểm tra |

Mục tiêu là chứng minh backend chỉ nhận lưu lượng từ nguồn trung gian được xác thực và vẫn áp dụng quyền theo principal cuối cùng. Không coi subnet nội bộ hoặc vị trí trong cùng cụm là bằng chứng thay thế.

## 9. Kiểm thử giả mạo metadata danh tính

Một gateway có thể xác minh chứng chỉ client rồi chuyển principal đến backend. Backend chỉ được tin metadata do thành phần trung gian được xác thực tạo ra.

Kiểm thử phòng thủ cần xác nhận:

- Metadata do client tự gửi bị xóa hoặc ghi đè ở gateway.
- Backend chỉ nhận metadata qua kênh từ gateway được tin cậy.
- Kết nối trực tiếp không thể tự khai báo principal của người khác.
- Metadata có cấu trúc, namespace, tenant và audience rõ ràng.
- Backend từ chối metadata thiếu, mâu thuẫn hoặc sai nguồn.
- Log ghi được thành phần đã xác minh và nguồn của principal.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| META-01 | Client không gửi metadata; gateway tạo từ chứng chỉ | Backend nhận principal đã xác minh |
| META-02 | Client gửi trường principal giả | Gateway loại bỏ/ghi đè; backend không dùng giá trị giả |
| META-03 | Kết nối trực tiếp tới backend kèm metadata tự khai báo | Từ chối |
| META-04 | Gateway gửi metadata qua kênh không được xác thực | Backend từ chối |
| META-05 | Metadata có tenant không khớp principal | Từ chối |
| META-06 | Metadata có audience không khớp backend | Từ chối |
| META-07 | Metadata cũ được phát lại trong ngữ cảnh khác | Từ chối theo ràng buộc phiên/thời hạn |

Không dùng tên header hoặc cách truyền cụ thể làm bằng chứng rằng metadata an toàn. Điều quan trọng là nguồn tạo, kênh truyền, tính toàn vẹn và cách backend xác minh.

## 10. Kiểm thử xác thực hai chiều giữa gateway và backend

Nếu gateway kết thúc TLS client-facing, backend cần xác thực gateway hoặc workload trung gian. Tùy kiến trúc, có thể dùng mTLS trên chặng gateway-backend hoặc một cơ chế tương đương có ràng buộc mật mã và nguồn gốc.

Các câu hỏi:

- Backend có xác minh chứng chỉ của gateway không?
- Gateway có được cấp principal riêng và đúng phạm vi không?
- Backend có từ chối chứng chỉ của workload không được phép đóng vai gateway không?
- Có phân biệt gateway của production với gateway của test không?
- Có giới hạn hành động mà gateway được phép thực hiện không?
- Khi chứng chỉ gateway bị thu hồi, backend cập nhật trạng thái trong thời gian nào?

Không nên cấp cho mọi workload trong cùng mạng khả năng giả làm gateway. Principal gateway phải được quản lý riêng và chỉ được sử dụng bởi thành phần được phê duyệt.

## 11. Kiểm thử downgrade và cấu hình xác thực thay thế

Một hệ thống có thể vô tình mở đường truy cập yếu hơn khi cấu hình chính không hoạt động. Ví dụ, gateway yêu cầu chứng chỉ nhưng một listener phụ chỉ kiểm tra mật khẩu; backend yêu cầu mTLS nhưng route dự phòng bỏ qua client authentication.

Kiểm thử cần rà soát:

- Giao thức hoặc listener thay thế.
- Cấu hình xác thực tùy chọn thay vì bắt buộc.
- Endpoint cũ còn hoạt động sau khi chuyển sang gateway mới.
- Quy tắc fallback khi không có client certificate.
- Chính sách khác nhau giữa IPv4/IPv6, public/private hoặc vùng mạng.
- Cấu hình failover và disaster recovery.
- Đường truy cập qua dịch vụ quản trị hoặc tác vụ nền.

Kết quả mong đợi là không có cơ chế fallback nào tự động làm yếu xác thực. Nếu một ngoại lệ được phê duyệt, cần giới hạn tài nguyên, thời gian, chủ thể và có log riêng.

## 12. Kiểm thử thu hồi, vô hiệu hóa và phiên đang hoạt động

Thu hồi chứng chỉ hoặc vô hiệu hóa principal không phải lúc nào cũng chấm dứt ngay một phiên đã xác thực. Cần kiểm tra cả kết nối mới và phiên đang tồn tại.

Các ca:

| ID | Sự kiện | Kết quả mong đợi |
|---|---|---|
| LIFE-01 | Chứng chỉ bị thu hồi trước kết nối mới | Kết nối mới bị từ chối |
| LIFE-02 | Principal bị vô hiệu hóa | Mapping hoặc policy từ chối |
| LIFE-03 | Người dùng bị gỡ khỏi nhóm quyền | Quyền mới không còn hiệu lực sau thời gian đồng bộ quy định |
| LIFE-04 | Workload bị ngừng đăng ký | Không nhận chứng chỉ mới |
| LIFE-05 | Phiên dài đang hoạt động khi quyền bị thu hồi | Phiên bị giới hạn/chấm dứt theo chính sách |
| LIFE-06 | Trust bundle thay đổi | Điểm xác minh áp dụng phiên bản mới theo SLA |
| LIFE-07 | Chứng chỉ được cấp lại với key mới | Chứng chỉ mới hoạt động, chứng chỉ cũ bị xử lý theo policy |

Đo thời gian từ lúc thay đổi trạng thái được phê duyệt đến lúc tất cả điểm thực thi áp dụng. Đây là một chỉ số bảo mật vận hành, không chỉ là chi tiết triển khai.

## 13. Kiểm thử phân tách tenant và môi trường

Một principal hợp lệ trong tenant A không nên tự động được chấp nhận trong tenant B. Tương tự, chứng chỉ test không nên được chấp nhận trong production nếu hai môi trường có ranh giới tin cậy riêng.

Kiểm thử:

- Cùng tên người dùng ở hai tenant.
- Cùng tên workload trong hai namespace.
- Chứng chỉ do CA test cấp gửi tới dịch vụ production.
- Chứng chỉ production gửi tới endpoint test có policy khác.
- Principal hợp lệ nhưng audience hoặc tenant không khớp.
- Alias được đăng ký trong một tenant nhưng chưa được cấp ở tenant khác.
- Thay đổi tenant hoặc chuyển chủ sở hữu.

Kết quả phải bảo đảm tenant và môi trường là thành phần của ngữ cảnh ánh xạ, không bị bỏ qua vì tên định danh giống nhau.

## 14. Kiểm thử lỗi và hành vi fail-closed

Hệ thống cần xác định cách xử lý khi thành phần xác minh hoặc policy không sẵn sàng. Không nên mặc định lỗi hạ tầng sẽ cho phép yêu cầu đi qua.

| Thành phần gặp lỗi | Hành vi cần kiểm tra |
|---|---|
| CA/trust store không đọc được | Không chấp nhận chứng chỉ chưa xác minh |
| OCSP/CRL hoặc nguồn trạng thái không sẵn sàng | Áp dụng chính sách cache/fail-closed đã phê duyệt |
| Identity registry không phản hồi | Không gán principal tùy tiện |
| Policy service không phản hồi | Không tự động cho phép hành động bảo vệ |
| Gateway mất kết nối backend | Không chuyển sang route không có kiểm soát |
| Backend không xác minh được gateway | Từ chối chặng kết nối |
| Audit pipeline gián đoạn | Có cơ chế lưu đệm/giám sát, không làm lộ bí mật |

Nếu hệ thống có chế độ hoạt động suy giảm được phê duyệt, kiểm thử cần chứng minh chế độ đó có phạm vi và thời hạn rõ, chỉ cho phép hành động rủi ro thấp và được ghi nhận đầy đủ.

## 15. Quy trình thực hiện một ca kiểm thử

Mỗi ca kiểm thử nên có:

1. **ID:** mã duy nhất để tham chiếu.
2. **Mục tiêu:** lớp kiểm soát cần xác minh.
3. **Tiền điều kiện:** chứng chỉ, principal, policy và route cần thiết.
4. **Dữ liệu thử:** danh tính, tenant, tài nguyên và hành động.
5. **Thao tác:** gửi yêu cầu qua đường được phê duyệt trong môi trường thử nghiệm.
6. **Kết quả mong đợi:** cho phép hoặc từ chối cùng lý do.
7. **Kết quả thực tế:** mã phản hồi, sự kiện xác thực và policy decision.
8. **Bằng chứng:** trace ID, log tham chiếu, phiên bản trust/policy và thời điểm.
9. **Kết luận:** PASS, FAIL hoặc BLOCKED.
10. **Liên kết lỗi:** ticket, chủ sở hữu và hành động khắc phục.

### Mẫu ghi nhận

| Trường | Giá trị mẫu |
|---|---|
| Test ID | GW-04 |
| Mục tiêu | Backend không nhận kết nối trực tiếp không có gateway identity |
| Chủ thể | Client thử nghiệm không có principal gateway |
| Đường truy cập | Kết nối trực tiếp trong môi trường kiểm thử |
| Kết quả mong đợi | Từ chối trước khi xử lý tài nguyên |
| Bằng chứng | Trace ID, backend auth event, decision reason |
| Kết quả thực tế | Ghi nhận sau khi chạy |
| Trạng thái | PASS / FAIL / BLOCKED |

Không đánh dấu PASS chỉ vì client nhận một lỗi chung. Cần xác nhận yêu cầu bị từ chối bởi đúng lớp bảo vệ và không có tác động phụ lên tài nguyên.

## 16. Đánh giá kết quả và phân loại phát hiện

### PASS

Ca kiểm thử PASS khi:

- Kết quả thực tế khớp với kết quả mong đợi.
- Quyết định được thực hiện ở đúng thành phần.
- Không có đường phụ cho phép cùng yêu cầu vượt qua.
- Log và trace đủ để giải thích quyết định.
- Không làm lộ bí mật hoặc dữ liệu ngoài phạm vi.

### FAIL

Ca kiểm thử FAIL khi:

- Principal sai vẫn được chấp nhận.
- Quyền vượt quá ma trận được cho phép.
- Backend nhận yêu cầu không qua gateway hoặc không xác thực gateway.
- Metadata do client tự khai báo được backend tin.
- Chứng chỉ sai mục đích, hết hạn hoặc bị thu hồi vẫn được chấp nhận.
- Thay đổi trạng thái không có hiệu lực trong thời gian quy định.

### BLOCKED

Ca kiểm thử BLOCKED khi môi trường, dữ liệu, quyền kiểm thử hoặc telemetry chưa đủ để kết luận. BLOCKED không phải PASS. Cần ghi rõ điều kiện còn thiếu và người chịu trách nhiệm cung cấp.

### Mức độ phát hiện

| Mức độ | Ví dụ |
|---|---|
| Nghiêm trọng | Bỏ qua gateway cho phép truy cập tài nguyên nhạy cảm; principal không hợp lệ nhận quyền quản trị |
| Cao | Tenant khác truy cập dữ liệu; metadata giả mạo được tin; thu hồi không có hiệu lực |
| Trung bình | Một endpoint phụ thiếu log hoặc kiểm tra không đồng nhất nhưng chưa chứng minh truy cập trái phép |
| Thấp | Thiếu trường audit không ảnh hưởng quyết định hiện tại nhưng làm giảm khả năng điều tra |

Mức độ cuối cùng cần xét độ nhạy tài nguyên, khả năng khai thác, phạm vi chủ thể và tác động thực tế.

## 17. Bằng chứng và khả năng kiểm toán

Một kết luận kiểm thử cần bằng chứng đủ để người khác có thể xem xét lại:

- Test ID và thời điểm thực hiện.
- Principal dự kiến và loại chủ thể.
- Fingerprint hoặc serial tham chiếu của chứng chỉ thử nghiệm.
- Trust domain, CA và phiên bản trust bundle.
- Route, gateway và backend liên quan.
- Policy version và quyết định.
- Trace/correlation ID.
- Kết quả mong đợi và thực tế.
- Log từ gateway và backend.
- Tài nguyên thử nghiệm có bị thay đổi hay không.

Không đính kèm private key, token, session secret hoặc toàn bộ dữ liệu cá nhân vào báo cáo. Dùng mã tham chiếu và vùng lưu trữ được phân quyền.

### Kiểm tra tính nhất quán của log

Đối chiếu sự kiện ở cả hai phía:

1. Gateway ghi nhận chứng chỉ client nào đã được xác minh.
2. Gateway ghi principal nào được ánh xạ.
3. Gateway ghi policy nào đã quyết định.
4. Backend ghi nhận gateway/workload trung gian nào đã kết nối.
5. Backend ghi principal nhận được và nguồn metadata.
6. Backend ghi quyết định cuối cùng đối với tài nguyên.

Nếu principal hoặc correlation ID khác nhau giữa hai phía, cần điều tra việc chuyển metadata hoặc việc ghi log trước khi kết luận kiểm thử đạt.

## 18. Khắc phục phát hiện và kiểm thử lại

Khi phát hiện lỗi, khắc phục ở đúng lớp:

| Phát hiện | Hướng khắc phục |
|---|---|
| Ánh xạ sai SAN | Sửa profile và quy tắc chọn định danh |
| Principal trùng giữa tenant | Bổ sung trust domain/namespace và ràng buộc duy nhất |
| Chứng chỉ sai mục đích được chấp nhận | Siết kiểm tra EKU, Key Usage và profile |
| Backend cho phép kết nối trực tiếp | Bắt buộc xác thực gateway/workload tại backend và loại bỏ route ngoài phạm vi |
| Header danh tính bị giả mạo | Xóa metadata đầu vào, xác thực nguồn gateway và bảo vệ kênh chuyển tiếp |
| Policy quá rộng | Chuyển sang quyền tối thiểu theo hành động/tài nguyên |
| Thu hồi chậm | Cải thiện phân phối trạng thái và giám sát coverage |
| Phiên cũ giữ quyền | Giới hạn session, TTL cache và cơ chế vô hiệu hóa |
| Thiếu log | Bổ sung event và correlation theo ranh giới tin cậy |

Sau khi sửa, chạy lại ca kiểm thử thất bại và các ca hồi quy liên quan. Một thay đổi ở gateway có thể ảnh hưởng route dự phòng, backend khác hoặc luồng service-to-service. Chỉ đóng phát hiện khi có bằng chứng xác nhận hành vi đã được sửa.

## 19. Anti-pattern trong kiểm thử ánh xạ quyền và gateway

| Anti-pattern | Vì sao không đủ | Cách làm tốt hơn |
|---|---|---|
| Chỉ thử một chứng chỉ hợp lệ | Không kiểm tra đường từ chối | Thử cả chứng chỉ sai, principal sai và trạng thái bị thu hồi |
| Chỉ kiểm tra gateway public | Bỏ sót backend hoặc listener phụ | Kiểm kê và kiểm thử mọi đường truy cập |
| Coi mạng nội bộ là đáng tin | Workload nội bộ vẫn có thể bị xâm phạm | Xác thực workload trên từng ranh giới |
| Chỉ kiểm tra quyền đọc | Bỏ sót quyền ghi/quản trị quá rộng | Kiểm tra ma trận hành động và tài nguyên |
| Chỉ kiểm tra status code | Không biết lớp nào đã từ chối | Đối chiếu log, trace và policy decision |
| Dùng principal giả lập không có registry | Không kiểm tra ánh xạ thực tế | Dùng danh tính thử nghiệm được đăng ký rõ |
| Bỏ qua nhiều SAN | Có thể ánh xạ mơ hồ | Kiểm thử alias và trường hợp xung đột |
| Tin header danh tính từ client | Metadata có thể bị giả mạo | Chỉ tin metadata từ proxy đã xác thực |
| Không thử kết nối trực tiếp backend | Không phát hiện bypass gateway | Có ca kiểm thử riêng cho backend exposure |
| Chỉ thử khi policy service hoạt động | Bỏ sót hành vi fail-open | Kiểm thử lỗi phụ thuộc có kiểm soát |
| Không kiểm tra phiên đang hoạt động | Thu hồi có thể không có hiệu lực ngay | Kiểm tra session và cache sau thay đổi |
| Đánh dấu BLOCKED là PASS | Tạo cảm giác an toàn sai | Giữ trạng thái BLOCKED cho đến khi có bằng chứng |

## 20. Kế hoạch kiểm thử tổng hợp

Một kế hoạch tối thiểu có thể tổ chức theo các nhóm sau:

| Nhóm | Phạm vi | Kết quả cần có |
|---|---|---|
| Certificate validation | CA, path, validity, status, EKU, SAN | Chứng chỉ sai bị từ chối |
| Identity mapping | Loại chủ thể, namespace, alias, nhiều SAN | Principal đúng và duy nhất |
| Authorization | Hành động, tài nguyên, tenant, vai trò | Quyền khớp ma trận |
| Gateway enforcement | Public, private, direct backend, route phụ | Không có đường bỏ qua |
| Metadata provenance | Header, claim, proxy identity, audience | Backend chỉ tin nguồn xác thực |
| Lifecycle | Thu hồi, vô hiệu hóa, cấp lại, session | Thay đổi có hiệu lực theo SLA |
| Resilience | CA, registry, policy, gateway mất kết nối | Không tự động mở quyền |
| Audit | Log, trace, policy version, correlation | Có thể tái hiện quyết định |

Kế hoạch cần gắn mỗi nhóm với người phụ trách, môi trường, dữ liệu thử, tiêu chí hoàn thành và bằng chứng lưu trữ. Ưu tiên kiểm thử những đường có quyền truy cập tài nguyên nhạy cảm hoặc có khả năng bỏ qua gateway.

## 21. Checklist trước khi kết luận thiết kế đạt

**Xác minh và ánh xạ**

- [ ] Chỉ chấp nhận CA, profile và mục đích chứng chỉ được phê duyệt.
- [ ] Chọn đúng loại SAN hoặc nguồn định danh.
- [ ] Không fallback âm thầm sang CN hoặc tên hiển thị.
- [ ] Principal gắn với trust domain, loại chủ thể và namespace.
- [ ] Nhiều SAN mâu thuẫn hoặc ánh xạ không duy nhất bị từ chối.
- [ ] Người dùng, thiết bị và workload có ranh giới riêng.

**Phân quyền**

- [ ] Có ma trận principal–resource–action.
- [ ] Kiểm tra cả quyền được phép và bị cấm.
- [ ] Tenant, audience và môi trường được ràng buộc.
- [ ] Không suy quyền từ chuỗi tên hoặc việc chứng chỉ hợp lệ.
- [ ] Thu hồi và thay đổi nhóm/quyền có hiệu lực theo thời gian quy định.

**Gateway và backend**

- [ ] Đã kiểm kê public, private, quản trị, dự phòng và route phụ.
- [ ] Backend xác thực gateway hoặc workload trung gian được phép.
- [ ] Kết nối trực tiếp không được phép bị từ chối.
- [ ] Metadata client tự gửi bị loại bỏ hoặc ghi đè.
- [ ] Backend xác minh nguồn, audience và tính toàn vẹn metadata.
- [ ] Không có fallback làm yếu xác thực khi gateway hoặc policy store lỗi.

**Bằng chứng và vận hành**

- [ ] Log gateway và backend liên kết được bằng correlation ID.
- [ ] Ghi nhận trust bundle và policy version.
- [ ] Không lưu private key, token hoặc bí mật phiên.
- [ ] Ca kiểm thử có trạng thái PASS/FAIL/BLOCKED rõ ràng.
- [ ] Phát hiện có chủ sở hữu, mức độ và kế hoạch khắc phục.
- [ ] Ca thất bại được chạy lại sau sửa đổi và có hồi quy liên quan.

## 22. Nguyên tắc cần nhớ

Kiểm thử ánh xạ quyền phải chứng minh chứng chỉ được chuyển thành đúng principal và principal chỉ nhận quyền phù hợp với hành động, tài nguyên, tenant và ngữ cảnh. Kiểm thử gateway phải chứng minh mọi đường tới backend đều đi qua một ranh giới xác thực được tin cậy, hoặc backend tự thực thi kiểm soát tương đương. Mạng nội bộ, header danh tính và chữ ký CA riêng lẻ không thay thế được chuỗi xác minh đầy đủ.

Hãy kiểm thử cả đường thành công lẫn đường từ chối: chứng chỉ sai, SAN mơ hồ, principal không đăng ký, quyền vượt phạm vi, metadata giả mạo, kết nối trực tiếp, route phụ, thu hồi và lỗi phụ thuộc. Thu thập bằng chứng ở gateway lẫn backend, sửa đúng lớp gây lỗi và chạy lại kiểm thử hồi quy. Chỉ kết luận thiết kế đạt khi mọi trường hợp quan trọng có kết quả mong đợi, có thể giải thích và có bằng chứng kiểm toán.
