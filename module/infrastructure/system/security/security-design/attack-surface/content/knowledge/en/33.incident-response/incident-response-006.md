# Data exfiltration path

## Mục tiêu bài học

Rò rỉ dữ liệu có thể diễn ra qua nhiều bước và nhiều kênh: kẻ tấn công truy cập một hệ thống, tìm dữ liệu có giá trị, tập hợp dữ liệu, chuyển dữ liệu tới một vị trí trung gian rồi gửi ra ngoài qua HTTPS, DNS, dịch vụ lưu trữ đám mây, email hoặc một kết nối đã được cho phép. Trong ứng phó sự cố, đội bảo mật cần tái dựng đường đi này để xác định dữ liệu nào có thể đã rời khỏi phạm vi kiểm soát và ngăn việc truyền tiếp.

Sau bài học, người học có thể:

- Mô tả các giai đoạn thường gặp trong một đường rò rỉ dữ liệu.
- Kết hợp log danh tính, endpoint, mạng, cloud và ứng dụng để dựng lại nguồn, đường truyền và đích đến.
- Đánh giá loại dữ liệu, phạm vi ảnh hưởng và mức độ chắc chắn của bằng chứng.
- Thực hiện biện pháp ngăn chặn có kiểm soát, bảo toàn chứng cứ và theo dõi quá trình khôi phục.

## 1. Đường rò rỉ dữ liệu là gì?

**Data exfiltration path** là chuỗi bước và kênh mà qua đó dữ liệu được truy cập, tập hợp, di chuyển và chuyển ra khỏi môi trường được phép. Đường này có thể đi qua một máy chủ bị xâm nhập, tài khoản hợp lệ bị đánh cắp, workload cloud, ứng dụng SaaS hoặc một tích hợp bên thứ ba.

Một đường rò rỉ thường có các giai đoạn sau:

1. **Truy cập ban đầu:** kẻ tấn công chiếm tài khoản, khai thác ứng dụng, sử dụng thiết bị bị xâm nhập hoặc lạm dụng quyền của một tích hợp.
2. **Khám phá dữ liệu:** tìm hệ thống lưu trữ, database, thư mục dùng chung, kho secret, bản sao lưu hoặc dữ liệu trong SaaS.
3. **Thu thập:** đọc, truy vấn, sao chép hoặc xuất dữ liệu từ các nguồn khác nhau.
4. **Tập kết:** gom dữ liệu vào thư mục tạm, archive, snapshot, bucket trung gian hoặc máy chủ bị kiểm soát.
5. **Truyền ra ngoài:** gửi dữ liệu qua web, DNS, email, giao thức quản trị, dịch vụ chia sẻ tệp, API cloud hoặc kênh điều khiển đã có.
6. **Che giấu hoặc duy trì truy cập:** xóa log, đổi tên tệp, chia nhỏ dữ liệu, dùng tài khoản hợp lệ hoặc tiếp tục duy trì token để quay lại.

Không phải sự cố nào cũng có đủ các giai đoạn trên. Kẻ tấn công có thể xuất dữ liệu trực tiếp từ database qua một tài khoản bị chiếm mà không cần tạo archive hoặc máy chủ trung gian. Vì vậy, quá trình điều tra phải dựa trên bằng chứng của môi trường thực tế.

Đường rò rỉ cũng khác với luồng dữ liệu hợp lệ. Một hệ thống có thể thường xuyên gửi bản sao lưu tới kho lưu trữ bên ngoài. Hoạt động đó chỉ trở thành dấu hiệu đáng ngờ khi đích, danh tính, thời điểm, khối lượng hoặc loại dữ liệu khác với mục đích đã được phê duyệt.

## 2. Mô hình hóa đường đi của dữ liệu

Khi tiếp nhận cảnh báo, hãy dựng sơ đồ theo các thành phần sau:

- **Nguồn dữ liệu:** database, object storage, file share, hệ thống CRM, kho log, bản sao lưu hoặc máy người dùng.
- **Danh tính thực hiện:** người dùng, service account, workload identity, access key, OAuth application hoặc token.
- **Điểm thu thập:** endpoint, máy chủ, container, API, tác vụ xuất dữ liệu hoặc ứng dụng SaaS.
- **Vị trí tập kết:** thư mục tạm, archive, bucket, máy chủ trung gian hoặc vùng lưu trữ cá nhân.
- **Kênh truyền:** HTTPS, DNS, email, SFTP, API, công cụ đồng bộ, remote management hoặc giao thức khác.
- **Đích nhận:** IP, hostname, tenant SaaS, tài khoản lưu trữ, địa chỉ email hoặc dịch vụ bên ngoài.
- **Bằng chứng:** audit log, network flow, proxy log, DNS log, endpoint telemetry, application log, cloud activity và dấu thời gian.

Mỗi cạnh trong sơ đồ nên có thông tin về thời điểm, giao thức, danh tính, khối lượng ước tính và nguồn bằng chứng. Phân biệt dữ kiện đã xác nhận với giả thuyết. Ví dụ, log cho thấy một máy chủ gửi 2 GB tới một địa chỉ IP; điều đó chưa đủ để kết luận toàn bộ dữ liệu gửi đi là dữ liệu khách hàng. Cần kết hợp log ứng dụng, truy vấn database, tệp được đọc và thông tin về đích nhận.

Một sơ đồ điều tra đơn giản có thể như sau:

```mermaid
flowchart LR
    A[Nguồn dữ liệu nhạy cảm] -->|Truy vấn bằng danh tính bị chiếm| B[Workload hoặc endpoint]
    B -->|Sao chép và tập kết| C[Vùng lưu trữ trung gian]
    C -->|HTTPS hoặc API| D[Dịch vụ bên ngoài]
    B -.-> E[Log danh tính và endpoint]
    C -.-> F[Log truy cập lưu trữ]
    D -.-> G[Proxy, DNS và network flow]
```

Sơ đồ không cần mô tả mọi gói tin. Nó cần giúp đội ứng phó trả lời được dữ liệu bắt đầu ở đâu, ai hoặc thành phần nào đã truy cập, đi qua những hệ thống nào và có thể đã tới đích nào.

## 3. Nhận diện các kênh có thể bị lạm dụng

Kẻ tấn công thường tận dụng các kênh đã tồn tại trong môi trường. Một kết nối được phép về mặt mạng không có nghĩa mọi dữ liệu truyền qua kết nối đó đều hợp lệ.

| Kênh | Dấu hiệu cần điều tra | Nguồn bằng chứng hữu ích |
|---|---|---|
| HTTPS và web API | Tải lên hoặc tải xuống bất thường, đích mới, phiên làm việc dài, request tăng đột biến | Proxy, web gateway, API gateway, application log, network flow |
| DNS | Truy vấn tới tên miền hiếm, số lượng truy vấn lớn, tên truy vấn dài hoặc tần suất khác thường | DNS resolver log, endpoint telemetry, network sensor |
| Email | Xuất hiện quy tắc chuyển tiếp lạ, gửi nhiều tệp đính kèm, truy cập mailbox bất thường | Mail audit, message trace, mailbox rule audit, identity log |
| Cloud storage và SaaS | Tạo liên kết chia sẻ công khai, tải xuống hàng loạt, tạo token hoặc ứng dụng OAuth mới | Cloud audit log, storage access log, SaaS audit, identity provider log |
| SFTP và giao thức truyền tệp | Kết nối tới máy chủ mới, tài khoản hoặc lịch truyền khác thường | Firewall, proxy, SFTP server log, endpoint telemetry |
| Kênh điều khiển và quản trị từ xa | Dữ liệu được chuyển qua phiên remote, công cụ quản trị hoặc kênh điều khiển đã có | EDR, process telemetry, remote access log, network flow |
| Thiết bị và phương tiện vật lý | Sao chép sang USB, thiết bị lưu trữ hoặc thiết bị ngoại vi không được phép | Endpoint DLP, device control log, EDR, kiểm kê thiết bị |

Không nên dựa vào một chỉ báo đơn lẻ. Một đợt tải xuống lớn có thể là hoạt động sao lưu hợp lệ; một tên miền mới có thể là dịch vụ doanh nghiệp vừa triển khai. Cần đối chiếu với lịch thay đổi, chủ sở hữu, mục đích nghiệp vụ và hành vi trước đó của danh tính hoặc workload.

## 4. Phát hiện và xác định phạm vi

### 4.1. Bảo toàn mốc thời gian

Ghi nhận thời điểm cảnh báo, múi giờ, nguồn log và độ lệch đồng hồ nếu có. Chuẩn hóa mốc thời gian để đối chiếu sự kiện giữa endpoint, cloud, proxy, DNS và hệ thống danh tính. Lưu bản gốc hoặc bản xuất có kiểm soát; ghi lại người thu thập, thời điểm, cách thu thập và mã băm khi quy trình yêu cầu.

### 4.2. Xác định danh tính và điểm truy cập

Tìm tài khoản, access key, role, OAuth application, service account hoặc workload identity liên quan. Kiểm tra đăng nhập bất thường, vị trí, thiết bị, MFA, cấp token, thay đổi quyền, đăng ký ứng dụng và hành động giả mạo role. Với tài khoản dịch vụ, xác định workload nào đã sử dụng credential và liệu credential đó có thể được dùng ở nơi khác.

### 4.3. Xác định dữ liệu có thể bị truy cập

Đối chiếu truy vấn, sự kiện đọc, thao tác export, quyền truy cập object, hoạt động mailbox và log ứng dụng. Xác định loại dữ liệu, chủ sở hữu, phân loại, số lượng bản ghi hoặc tệp và thời gian dữ liệu bị truy cập. Nếu không thể xác định chính xác nội dung, ghi rõ phạm vi có thể bị ảnh hưởng theo quyền mà danh tính đã có.

### 4.4. Xác định khối lượng và đích truyền

So sánh lưu lượng theo danh tính, workload, giao thức, đích và thời gian với đường cơ sở bình thường. Kiểm tra DNS, proxy, firewall, NAT, VPC flow log, endpoint network event và log của dịch vụ đích. Với cloud, xem xét cả hoạt động tải xuống, tạo snapshot, sao chép liên tài khoản, chia sẻ công khai và thay đổi policy.

### 4.5. Đánh giá mức độ chắc chắn

Phân loại kết luận theo mức độ bằng chứng, ví dụ:

- **Đã xác nhận:** có bằng chứng trực tiếp về dữ liệu hoặc đối tượng đã được chuyển tới đích không được phép.
- **Có khả năng:** có hoạt động truy cập và truyền bất thường phù hợp với đường rò rỉ, nhưng chưa xác định đầy đủ nội dung hoặc đích cuối.
- **Chưa xác định:** có cảnh báo hoặc dấu hiệu truy cập, nhưng dữ liệu hiện có chưa chứng minh được hành vi truyền ra ngoài.

Không biến việc thiếu log thành bằng chứng rằng không có rò rỉ. Nếu log bị tắt, bị xóa hoặc không bao phủ một dịch vụ, cần ghi nhận khoảng trống và mở rộng điều tra sang nguồn khác.

## 5. Quy trình ứng phó theo đường rò rỉ

### Bước 1: Mở hồ sơ sự cố và xác định người điều phối

Ghi nhận cảnh báo, hệ thống liên quan, người phát hiện, mốc thời gian và mức độ ưu tiên ban đầu. Chỉ định người điều phối sự cố, đầu mối kỹ thuật, chủ sở hữu dữ liệu và đầu mối pháp lý hoặc quyền riêng tư khi cần. Dùng một kênh trao đổi được kiểm soát để tránh phát tán thêm dữ liệu nhạy cảm.

### Bước 2: Thu thập chứng cứ ban đầu

Lưu log danh tính, endpoint, cloud, ứng dụng, proxy, DNS và network flow trong khoảng thời gian liên quan. Ghi nhận trạng thái tài nguyên, cấu hình quyền, phiên đăng nhập, token, quy tắc chia sẻ và danh sách đích mạng. Với thiết bị hoặc workload nghi bị xâm nhập, cân nhắc thu thập dữ liệu điều tra theo quy trình của tổ chức trước khi tắt hoặc khởi động lại.

### Bước 3: Dựng đường đi và xác định dữ liệu

Nối các sự kiện theo danh tính, địa chỉ, process, request ID, object ID và thời gian. Xác định nguồn, điểm tập kết, kênh truyền và đích có thể liên quan. Đánh dấu những cạnh chưa có bằng chứng và yêu cầu nguồn log bổ sung.

### Bước 4: Ngăn việc truyền tiếp

Chọn biện pháp theo đường đã xác định và mức độ ảnh hưởng tới hoạt động kinh doanh. Các hành động có thể gồm:

- Thu hồi token, key hoặc phiên đăng nhập bị lạm dụng; vô hiệu hóa danh tính bị chiếm theo quy trình.
- Chặn hoặc giới hạn đích truyền đã xác định tại proxy, firewall, DNS hoặc lớp egress.
- Tạm dừng tác vụ export, tích hợp hoặc ứng dụng OAuth bị lạm dụng.
- Thu hồi liên kết chia sẻ, quyền công khai hoặc quyền truy cập liên tài khoản không hợp lệ.
- Cô lập endpoint hoặc workload bị xâm nhập, đồng thời duy trì phương án vận hành an toàn cho dịch vụ quan trọng.
- Giới hạn truy cập vào nguồn dữ liệu bị ảnh hưởng và bảo vệ bản sao còn lại.

Trước khi thực hiện, cân nhắc khả năng kẻ tấn công đang dùng cùng danh tính cho hoạt động hợp lệ, ảnh hưởng tới dịch vụ quan trọng và cách bảo toàn bằng chứng. Nếu có nguy cơ tiếp tục thất thoát nghiêm trọng, ưu tiên ngăn truyền dữ liệu theo quy trình ứng phó khẩn cấp và ghi lại hành động, người phê duyệt cùng thời điểm.

### Bước 5: Đánh giá phạm vi ảnh hưởng

Xác định dữ liệu đã được truy cập, dữ liệu có khả năng đã truyền, số lượng đối tượng bị ảnh hưởng, thời gian sự cố và các hệ thống liên quan. Phân biệt dữ liệu đã đọc, dữ liệu đã tập kết và dữ liệu có bằng chứng đã rời khỏi môi trường. Xác định liệu bản sao lưu, snapshot, log, mailbox hoặc kho lưu trữ khác có cùng dữ liệu hay không.

### Bước 6: Loại bỏ nguyên nhân và khôi phục

Loại bỏ cơ chế truy cập trái phép, xử lý persistence, thay credential bị lộ, sửa quyền, cập nhật cấu hình egress và khắc phục lỗ hổng ban đầu. Kiểm tra các tài khoản, ứng dụng OAuth, khóa, rule chuyển tiếp email, bucket policy, scheduled job và kết nối mới được tạo trong thời gian sự cố.

Chỉ đưa hệ thống trở lại hoạt động sau khi xác minh quyền truy cập, giám sát và biện pháp bảo vệ đã được khôi phục. Tiếp tục theo dõi dấu hiệu tái xuất hiện của cùng danh tính, đích nhận hoặc hành vi.

### Bước 7: Báo cáo và cải thiện

Lập dòng thời gian, mô tả đường rò rỉ, dữ liệu và hệ thống bị ảnh hưởng, biện pháp đã thực hiện, khoảng trống bằng chứng và rủi ro còn lại. Đánh giá việc thông báo cho khách hàng, đối tác hoặc cơ quan có thẩm quyền theo nghĩa vụ pháp lý và quy trình của tổ chức. Chuyển các phát hiện thành hành động cải thiện có người chịu trách nhiệm và ngày hoàn thành.

## 6. Ví dụ: dữ liệu khách hàng được chuyển qua cloud storage

Một tài khoản dịch vụ của ứng dụng báo cáo có quyền đọc dữ liệu đơn hàng và ghi vào một bucket lưu trữ. Hệ thống giám sát phát hiện tài khoản này tải xuống lượng dữ liệu lớn ngoài khung giờ thường lệ, sau đó một bucket mới được tạo trong một cloud account khác và nhận nhiều object.

Đội ứng phó điều tra theo trình tự:

1. Đối chiếu audit log để xác định access key hoặc role được dùng, nguồn gọi API, thời điểm và các thao tác đọc dữ liệu.
2. Kiểm tra workload đã sử dụng danh tính, process liên quan và thay đổi cấu hình gần thời điểm cảnh báo.
3. Đối chiếu object access log và network flow để xác định dữ liệu được đọc, khối lượng truyền và bucket đích.
4. Kiểm tra chủ sở hữu bucket đích, policy, quyền chia sẻ và các danh tính đã truy cập bucket.
5. Thu thập log và thông tin cấu hình trước khi thu hồi credential; sau đó vô hiệu hóa key bị lạm dụng, giới hạn quyền của role và chặn đường truyền đã xác định.
6. Xác định dữ liệu nào có bằng chứng đã được sao chép, dữ liệu nào chỉ có thể đã bị truy cập và khoảng thời gian log còn thiếu.

Nếu bucket đích thuộc một tài khoản do tổ chức quản lý, đội có thể cô lập quyền truy cập, giữ nguyên bằng chứng và xử lý dữ liệu theo quy trình điều tra. Nếu bucket thuộc bên ngoài, không tự ý truy cập hoặc xóa dữ liệu ở hệ thống không thuộc quyền quản lý; cần phối hợp qua đầu mối có thẩm quyền và lưu bằng chứng về yêu cầu xử lý.

Sau khi khôi phục, đội thay credential, thu hẹp quyền đọc và ghi của tài khoản dịch vụ, thêm giới hạn khối lượng export, cảnh báo khi tạo bucket hoặc chia sẻ liên tài khoản bất thường và kiểm tra lại các ứng dụng sử dụng cùng danh tính.

## 7. Bảo toàn chứng cứ và quản lý dữ liệu nhạy cảm

Điều tra rò rỉ dữ liệu thường phải xử lý chính dữ liệu có nguy cơ bị lộ. Chỉ thu thập phần cần thiết, giới hạn người được truy cập và lưu bằng chứng trong vị trí được phê duyệt. Không gửi tệp dữ liệu nhạy cảm qua email hoặc kênh trao đổi thông thường để nhờ kiểm tra.

Với mỗi bằng chứng quan trọng, ghi nhận:

- Mã định danh, nguồn và hệ thống tạo ra bằng chứng.
- Người thu thập, thời điểm, múi giờ và phương pháp thu thập.
- Phạm vi thời gian, bộ lọc và truy vấn đã sử dụng.
- Mã băm hoặc cơ chế kiểm tra tính toàn vẹn khi phù hợp.
- Vị trí lưu trữ, quyền truy cập và lịch sử bàn giao.
- Những giới hạn như log thiếu, thời gian lưu giữ ngắn hoặc đồng hồ không đồng bộ.

Không xóa log, snapshot hoặc tài khoản liên quan trước khi xác định yêu cầu bảo toàn. Nếu phải cô lập hoặc thu hồi credential ngay để ngăn thất thoát, ghi lại trạng thái trước và sau hành động trong phạm vi có thể.

## 8. Những sai lầm thường gặp

- **Chỉ nhìn vào lưu lượng mạng:** bỏ sót dữ liệu được tải xuống qua API, chia sẻ trong SaaS hoặc đồng bộ qua công cụ hợp lệ.
- **Đồng nhất truy cập với rò rỉ:** có sự kiện đọc dữ liệu nhưng chưa có bằng chứng dữ liệu đã được truyền ra ngoài.
- **Chỉ theo dõi tài khoản người dùng:** bỏ qua service account, workload identity, access key và OAuth application.
- **Chặn một địa chỉ IP duy nhất:** bỏ sót tên miền, tài khoản lưu trữ, token hoặc kênh thay thế mà kẻ tấn công còn kiểm soát.
- **Thu hồi mọi credential ngay lập tức mà không điều phối:** có thể làm gián đoạn dịch vụ và gây mất dữ liệu điều tra; hành động khẩn cấp cần được phối hợp và ghi nhận.
- **Xóa hoặc khởi động lại hệ thống quá sớm:** làm mất dữ liệu tạm, trạng thái tiến trình hoặc chứng cứ cần thiết.
- **Bỏ qua dữ liệu ở bản sao:** dữ liệu có thể còn trong snapshot, backup, mailbox, cache hoặc bucket trung gian.
- **Kết luận không có sự cố vì thiếu log:** khoảng trống quan sát phải được nêu rõ và điều tra bằng nguồn khác.

## 9. Checklist điều tra đường rò rỉ dữ liệu

- [ ] Đã ghi nhận thời điểm, nguồn cảnh báo, người điều phối và phạm vi ban đầu.
- [ ] Đã bảo toàn log danh tính, endpoint, ứng dụng, cloud, proxy, DNS và network flow liên quan.
- [ ] Đã xác định nguồn dữ liệu, loại dữ liệu, chủ sở hữu và phân loại dữ liệu.
- [ ] Đã xác định danh tính, workload, token hoặc ứng dụng có thể đã truy cập dữ liệu.
- [ ] Đã dựng đường từ nguồn, điểm thu thập, nơi tập kết, kênh truyền tới đích nhận.
- [ ] Đã phân biệt dữ liệu được đọc, dữ liệu được tập kết và dữ liệu có bằng chứng đã truyền ra ngoài.
- [ ] Đã đánh giá khoảng trống log, độ lệch thời gian và mức độ chắc chắn của kết luận.
- [ ] Đã chọn biện pháp ngăn truyền tiếp có tính đến ảnh hưởng vận hành và bảo toàn chứng cứ.
- [ ] Đã thu hồi hoặc giới hạn credential, quyền chia sẻ và tích hợp bị lạm dụng.
- [ ] Đã xác định dữ liệu, bản sao, snapshot, backup và tài khoản liên quan.
- [ ] Đã khắc phục nguyên nhân, xác minh khôi phục và tăng cường giám sát tái diễn.
- [ ] Đã lập báo cáo, giao hành động cải thiện và xử lý nghĩa vụ thông báo theo quy trình.

## 10. Kết luận

Điều tra đường rò rỉ dữ liệu cần kết nối bằng chứng từ danh tính, endpoint, ứng dụng, cloud và mạng để xác định dữ liệu đi từ đâu, qua những thành phần nào và có thể đã tới đích nào. Đội ứng phó phải phân biệt truy cập, tập kết và truyền dữ liệu; bảo toàn chứng cứ; ngăn việc truyền tiếp; rồi khắc phục nguyên nhân và xác minh hệ thống đã an toàn trở lại. Chất lượng kết luận phụ thuộc vào dòng thời gian rõ ràng, phạm vi dữ liệu được xác định và các giới hạn bằng chứng được công khai.
