# Tài sản ngoài phạm vi

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích thế nào là tài sản ngoài phạm vi trong một hoạt động đánh giá bảo mật.
- Phân biệt tài sản trong phạm vi, ngoài phạm vi, có điều kiện và chưa xác minh.
- Xác định ranh giới dựa trên quyền sở hữu, quyền kiểm soát, kỹ thuật, danh tính, dữ liệu và phương pháp kiểm thử.
- Ghi nhận lý do loại trừ, người phê duyệt, thời hạn và rủi ro còn lại.
- Xử lý an toàn khi phát hiện tài sản ngoài phạm vi hoặc khi ranh giới chưa rõ.
- Duy trì danh sách phạm vi cập nhật trong suốt vòng đời đánh giá attack surface.

## 1. Tài sản ngoài phạm vi là gì?

**Tài sản ngoài phạm vi (out-of-scope asset)** là tài sản không được cho phép đưa vào một hoạt động đánh giá bảo mật cụ thể theo văn bản ủy quyền và tài liệu xác định phạm vi của hoạt động đó.

Tài sản có thể liên quan tới tổ chức, xuất hiện dưới tên miền của tổ chức, nằm trên cùng hạ tầng hoặc có kết nối với hệ thống đang đánh giá nhưng vẫn nằm ngoài phạm vi được phép. Việc nhìn thấy một tài sản trên Internet không tự động tạo quyền kiểm thử tài sản đó.

Ví dụ:

- Một tên miền thuộc nhà cung cấp SaaS được liên kết từ website của tổ chức.
- Một địa chỉ IP dùng chung của nhà cung cấp cloud, nơi có nhiều khách hàng cùng vận hành workload.
- Một hệ thống của khách hàng kết nối tới API của tổ chức.
- Một môi trường production bị loại khỏi đợt kiểm thử vì có thể ảnh hưởng tới dịch vụ đang hoạt động.
- Một tên miền của công ty con chưa được đưa vào văn bản ủy quyền.
- Một thiết bị do nhà thầu quản lý, dù thiết bị đó có kết nối vào mạng doanh nghiệp.

Phạm vi là một ranh giới về quyền và hoạt động. Nó cần được xác định trước khi kiểm thử, được diễn đạt đủ rõ để người thực hiện có thể tuân thủ và được cập nhật khi có thay đổi được phê duyệt.

### Phân biệt trạng thái phạm vi

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Trong phạm vi | Tài sản và phương pháp kiểm thử đã được cho phép | Thực hiện theo giới hạn đã phê duyệt |
| Ngoài phạm vi | Tài sản hoặc hoạt động bị loại trừ rõ ràng | Không thực hiện kiểm thử chủ động |
| Có điều kiện | Chỉ được kiểm tra theo điều kiện cụ thể | Tuân thủ điều kiện về thời gian, nguồn, phương pháp hoặc mức tác động |
| Chưa xác minh | Chưa đủ bằng chứng về quyền sở hữu hoặc quyền kiểm thử | Tạm dừng tương tác chủ động và yêu cầu xác minh |

Một tài sản ngoài phạm vi không đồng nghĩa với tài sản an toàn, không quan trọng hoặc không có rủi ro. Trạng thái này chỉ nói rằng hoạt động đánh giá hiện tại không có quyền kiểm thử tài sản đó. Rủi ro có thể cần được báo cho chủ sở hữu hoặc người điều phối để xử lý bằng một quy trình được ủy quyền riêng.

## 2. Vì sao cần xác định tài sản ngoài phạm vi?

### 2.1. Bảo vệ quyền sở hữu và trách nhiệm pháp lý

Hệ thống Internet thường kết nối nhiều tổ chức. Một trang web có thể sử dụng CDN, nền tảng lưu trữ, cổng thanh toán hoặc dịch vụ định danh do bên thứ ba vận hành. Một địa chỉ IP có thể phục vụ nhiều khách hàng. Tên miền của nhà cung cấp xuất hiện trong cấu hình không có nghĩa tổ chức có quyền thực hiện quét hoặc khai thác thử nghiệm trên hạ tầng đó.

Xác định rõ phạm vi giúp người kiểm thử biết ai có thẩm quyền cho phép, ai chịu trách nhiệm và cần có sự chấp thuận bổ sung nào trước khi tương tác.

### 2.2. Tránh ảnh hưởng tới dịch vụ và dữ liệu

Một hệ thống có thể đang phục vụ khách hàng, xử lý thanh toán, lưu dữ liệu nhạy cảm hoặc hỗ trợ hoạt động vận hành liên tục. Các hoạt động như quét cường độ cao, kiểm thử tải, gửi dữ liệu bất thường hoặc thay đổi trạng thái có thể gây gián đoạn.

Việc loại trừ hoặc giới hạn một tài sản có thể là biện pháp kiểm soát rủi ro vận hành. Quyết định này cần nêu rõ lý do và biện pháp thay thế để chủ sở hữu vẫn có thể quản lý rủi ro.

### 2.3. Giữ kết quả đánh giá chính xác

Nếu đưa nhầm tài sản của bên thứ ba vào báo cáo, tổ chức có thể gán sai lỗ hổng, chủ sở hữu hoặc mức độ ảnh hưởng. Nếu loại trừ tài sản mà không ghi nhận lý do, báo cáo lại có thể tạo cảm giác rằng toàn bộ môi trường đã được đánh giá.

Phạm vi rõ ràng giúp người đọc hiểu kết quả bao phủ những gì, còn điểm mù nào và phần nào cần một hoạt động đánh giá khác.

### 2.4. Hạn chế mở rộng phạm vi ngoài ý muốn

Trong quá trình khám phá, một tài sản có thể dẫn tới nhiều tài sản khác thông qua DNS, redirect, API, danh tính hoặc kết nối cloud. Nếu không có quy tắc ranh giới, người kiểm thử có thể tiếp tục tương tác với hệ thống chưa được phê duyệt.

Mỗi bước mở rộng cần được đối chiếu với danh sách phạm vi và văn bản ủy quyền. Không suy diễn quyền kiểm thử từ mối liên hệ kỹ thuật.

## 3. Những nguyên nhân thường khiến tài sản nằm ngoài phạm vi

### 3.1. Tài sản thuộc bên thứ ba

Các dịch vụ SaaS, CDN, nền tảng email, cổng thanh toán, dịch vụ chống DDoS và hệ thống của nhà cung cấp có thể xuất hiện trong kiến trúc của tổ chức. Quyền sử dụng dịch vụ không đồng nghĩa với quyền kiểm thử hạ tầng của nhà cung cấp.

Trong trường hợp này, hoạt động đánh giá thường tập trung vào cấu hình tenant, tài khoản, quyền truy cập và tích hợp thuộc quyền kiểm soát của tổ chức. Kiểm thử hạ tầng dùng chung cần có ủy quyền riêng từ bên có thẩm quyền.

### 3.2. Tài sản dùng chung hoặc môi trường đa khách hàng

Một địa chỉ IP, cluster, máy chủ lưu trữ hoặc nền tảng cloud có thể phục vụ nhiều tổ chức. Quét hoặc kiểm thử ở lớp hạ tầng có nguy cơ chạm tới dữ liệu và dịch vụ của khách hàng khác.

Cần phân biệt tài nguyên logic thuộc tenant của tổ chức với lớp hạ tầng vật lý hoặc dịch vụ dùng chung. Phạm vi nên chỉ rõ tài nguyên nào được kiểm tra và lớp nào do nhà cung cấp chịu trách nhiệm.

### 3.3. Tài sản của khách hàng, đối tác hoặc công ty liên kết

Các hệ thống có thể chia sẻ dữ liệu hoặc kết nối mạng với tổ chức nhưng thuộc quyền quản lý của một pháp nhân khác. Điều này thường gặp trong mô hình dịch vụ quản lý, triển khai tại khách hàng, liên doanh hoặc công ty con.

Cần xác minh pháp nhân sở hữu, người có thẩm quyền và phạm vi ủy quyền. Sự đồng ý của một nhóm kỹ thuật không nhất thiết thay thế được sự chấp thuận của chủ sở hữu tài sản.

### 3.4. Hệ thống trọng yếu hoặc nhạy cảm

Một hệ thống production, hệ thống điều khiển công nghiệp, nền tảng thanh toán hoặc dịch vụ khẩn cấp có thể bị loại khỏi một số kỹ thuật kiểm thử do rủi ro vận hành. Tuy nhiên, loại trừ cần được ghi rõ: toàn bộ tài sản, một số endpoint, một số kỹ thuật hay chỉ một khoảng thời gian.

Có thể vẫn thực hiện đánh giá cấu hình thụ động, rà soát kiến trúc hoặc xác minh qua chủ sở hữu nếu các hoạt động đó được cho phép.

### 3.5. Tài sản chưa xác minh được quyền sở hữu

Tên miền phụ, IP hoặc endpoint mới được phát hiện có thể chưa được đối chiếu với danh mục tài sản. Nó có thể thuộc một nhóm nội bộ, nhà cung cấp, khách hàng hoặc một tổ chức không liên quan.

Cho tới khi xác minh xong, hãy giữ trạng thái chưa xác minh. Không dùng tên gọi, logo, chứng thư hoặc vị trí IP làm bằng chứng duy nhất về quyền sở hữu và quyền kiểm thử.

### 3.6. Giới hạn về thời gian và phương pháp

Một tài sản có thể nằm trong phạm vi về mặt đối tượng nhưng một số hoạt động vẫn bị cấm hoặc giới hạn. Ví dụ, được phép kiểm tra cấu hình HTTPS nhưng không được kiểm thử tải; được phép đánh giá API staging trong khung giờ nhất định nhưng không được tạo hoặc xóa dữ liệu.

Vì vậy, phạm vi không chỉ là danh sách hostname và địa chỉ IP. Nó còn bao gồm phương pháp, danh tính sử dụng, dữ liệu, thời gian và mức độ tác động được cho phép.

## 4. Xác định ranh giới phạm vi trên nhiều lớp

### 4.1. Ranh giới tổ chức và pháp nhân

Ghi rõ tổ chức hoặc pháp nhân ủy quyền, đơn vị sở hữu tài sản, công ty con, đối tác và nhà cung cấp liên quan. Tên thương hiệu hoặc tên tập đoàn không đủ để chứng minh mọi đơn vị thành viên đều thuộc cùng một quyền ủy quyền.

### 4.2. Ranh giới tên miền và DNS

Cần chỉ rõ tên miền gốc, tên miền phụ, wildcard, bản ghi CNAME và các tên miền bên ngoài có liên quan. Không mặc định mọi tên miền phụ đều thuộc phạm vi chỉ vì chúng nằm dưới một tên miền gốc.

Ví dụ, phạm vi có thể cho phép kiểm tra **portal.example.com** và **api.example.com**, nhưng loại trừ **mail.example.com** do dịch vụ được vận hành bởi nhà cung cấp. Tên miền **vendor-example.net** có thể xuất hiện trong chuỗi redirect nhưng vẫn thuộc nhà cung cấp.

### 4.3. Ranh giới mạng và hạ tầng

Với IP và mạng, cần ghi chính xác dải địa chỉ, môi trường, tài khoản cloud, project, subscription, VPC/VNet, cluster hoặc tài nguyên logic được phép. Không mở rộng từ một IP đã được cho phép sang toàn bộ dải mạng lân cận.

Với hạ tầng dùng chung, cần xác định lớp tài nguyên thuộc tenant và lớp do nhà cung cấp kiểm soát. Nếu không thể tách ranh giới đủ chắc chắn, yêu cầu chủ sở hữu hoặc nhà cung cấp xác nhận trước khi kiểm thử.

### 4.4. Ranh giới ứng dụng và API

Phạm vi ứng dụng cần nêu rõ base URL, phiên bản API, endpoint, môi trường và chức năng được phép. Một API công khai có thể gọi tới dịch vụ của đối tác hoặc hệ thống khách hàng. Quyền kiểm thử API không tự động mở rộng sang hệ thống phía sau.

Cũng cần phân biệt kiểm thử giao diện công khai, API nội bộ, webhook, callback, endpoint quản trị và chức năng xử lý dữ liệu. Mỗi loại có thể có chủ sở hữu hoặc điều kiện kiểm tra khác nhau.

### 4.5. Ranh giới danh tính và quyền truy cập

Ghi rõ tài khoản thử nghiệm, tenant định danh, vai trò, nhóm người dùng và quyền được phép sử dụng. Không tự ý dùng tài khoản của nhân viên, khách hàng hoặc nhà cung cấp nếu chưa được cho phép.

Nếu hoạt động kiểm thử yêu cầu tài khoản có quyền cao, phải nêu rõ quyền đó được cấp cho mục đích nào, trong khoảng thời gian nào và ai có thể thu hồi. Token và bí mật dùng trong kiểm thử cần được quản lý theo quy trình an toàn.

### 4.6. Ranh giới dữ liệu

Xác định loại dữ liệu được phép xem hoặc sử dụng: dữ liệu giả lập, dữ liệu kiểm thử, dữ liệu đã ẩn danh hay dữ liệu production. Ghi rõ các loại dữ liệu không được truy cập, tải xuống, thay đổi hoặc lưu giữ.

Nếu vô tình nhìn thấy dữ liệu nhạy cảm ngoài dự kiến, dừng thao tác liên quan, không sao chép thêm và báo theo kênh đã thống nhất. Chỉ lưu bằng chứng tối thiểu cần thiết, theo quy định xử lý dữ liệu của hoạt động đánh giá.

### 4.7. Ranh giới phương pháp và thời gian

Tài liệu phạm vi cần nêu các kỹ thuật được phép, kỹ thuật bị cấm, mức độ tự động hóa, giới hạn tốc độ, thời gian kiểm tra và điều kiện dừng. Một tài sản trong phạm vi không có nghĩa mọi phương pháp đều được phép.

Ví dụ, có thể cho phép xác minh DNS và TLS nhưng cấm thử mật khẩu; cho phép quét nhẹ nhưng không cho phép kiểm thử tải hoặc khai thác làm thay đổi trạng thái hệ thống.

## 5. Quy trình xác định và xác nhận tài sản ngoài phạm vi

Một quy trình thực tế có thể triển khai theo các bước sau:

1. **Xác định mục tiêu đánh giá:** nêu câu hỏi bảo mật cần trả lời, hệ thống và môi trường liên quan.
2. **Xác nhận quyền ủy quyền:** xác định người hoặc pháp nhân có thẩm quyền phê duyệt hoạt động.
3. **Thu thập danh sách tài sản ban đầu:** sử dụng CMDB, DNS, cloud inventory, sơ đồ kiến trúc và thông tin từ chủ sở hữu.
4. **Đối chiếu quyền sở hữu và quyền kiểm soát:** xác định tài sản thuộc tổ chức, tenant của tổ chức hay bên thứ ba.
5. **Phân loại phạm vi:** đánh dấu trong phạm vi, ngoài phạm vi, có điều kiện hoặc chưa xác minh.
6. **Ghi lý do và điều kiện:** mô tả lý do loại trừ, hoạt động bị giới hạn, rủi ro vận hành và biện pháp thay thế.
7. **Xác nhận với các bên liên quan:** chủ sở hữu hệ thống, đội bảo mật, pháp chế, quản lý nhà cung cấp hoặc người điều phối.
8. **Phát hành danh sách có phiên bản:** lưu ngày hiệu lực, người phê duyệt, thời hạn và kênh xử lý thay đổi.
9. **Thiết lập kiểm soát kỹ thuật:** cấu hình allowlist và denylist, giới hạn mục tiêu và kiểm tra trước khi chạy công cụ.
10. **Rà soát trong quá trình thực hiện:** cập nhật khi phát hiện tài sản mới, thay đổi kiến trúc hoặc có yêu cầu mở rộng phạm vi.

Phạm vi phải đủ cụ thể để hai người thực hiện độc lập có thể đưa ra cùng một quyết định về việc một tài sản hoặc hành động có được phép hay không.

## 6. Quản lý danh sách tài sản ngoài phạm vi

Danh sách loại trừ nên là một phần của hồ sơ phạm vi, có cấu trúc và có thể kiểm tra lại.

| Trường | Nội dung |
|---|---|
| Asset ID | Mã định danh của tài sản |
| Tài sản | Tên miền, IP, ứng dụng, tenant hoặc dịch vụ |
| Chủ sở hữu | Pháp nhân, nhóm hoặc nhà cung cấp chịu trách nhiệm |
| Trạng thái phạm vi | Ngoài phạm vi, có điều kiện hoặc chưa xác minh |
| Lý do | Cơ sở kỹ thuật, nghiệp vụ, hợp đồng hoặc vận hành |
| Hoạt động bị loại trừ | Quét, xác thực, khai thác, truy cập dữ liệu hoặc thay đổi cấu hình |
| Điều kiện thay đổi | Văn bản ủy quyền hoặc xác nhận cần có |
| Người phê duyệt | Người có thẩm quyền chấp thuận quyết định |
| Ngày hiệu lực | Thời điểm bắt đầu áp dụng |
| Ngày rà soát/hết hạn | Thời điểm cần xem xét lại |
| Biện pháp thay thế | Rà soát cấu hình, xác minh qua owner hoặc đánh giá riêng |
| Bằng chứng | Nguồn xác nhận và phiên bản tài liệu |

Ví dụ dữ liệu minh họa:

~~~yaml
asset_id: EXT-014
asset: payments.vendor-example.net
asset_type: external_service
owner: payment-provider
scope_status: out_of_scope
reason: "Hạ tầng do nhà cung cấp vận hành; chưa có ủy quyền kiểm thử"
excluded_activities:
  - infrastructure_scanning
  - vulnerability_exploitation
  - load_testing
alternative_review:
  - tenant_configuration_review
  - integration_permission_review
approval:
  approver: vendor-management-owner
  effective_date: "2026-11-20"
  review_date: "2027-02-20"
evidence:
  - vendor_service_inventory
  - assessment_scope_v2
~~~

Ví dụ trên chỉ minh họa cách tổ chức dữ liệu. Trong hồ sơ thật, tên người phê duyệt, ngày tháng và tài liệu phải được lấy từ quy trình của tổ chức. Không dùng một bản ghi ví dụ làm bằng chứng ủy quyền.

### Lý do loại trừ phải đủ cụ thể

Các lý do như “không thuộc phạm vi” hoặc “nhạy cảm” chưa đủ để hỗ trợ quyết định. Hãy ghi rõ tài sản nào bị loại trừ, ai sở hữu, hoạt động nào không được phép và điều kiện để xem xét lại.

Nếu lý do là rủi ro vận hành, cần ghi hệ thống nào có thể bị ảnh hưởng và biện pháp đánh giá thay thế. Nếu lý do là quyền sở hữu của bên thứ ba, cần chỉ ra bên có thẩm quyền cấp phép bổ sung.

## 7. Xử lý khi phát hiện tài sản ngoài phạm vi

Trong quá trình khám phá attack surface, có thể phát hiện một tên miền, IP hoặc endpoint không có trong danh sách. Cách xử lý an toàn là:

1. **Dừng tương tác chủ động:** không tiếp tục quét, thử đăng nhập, khai thác, tải dữ liệu hoặc thay đổi trạng thái tài sản.
2. **Ghi nhận tối thiểu:** lưu thông tin quan sát cần thiết như tên tài sản, nguồn phát hiện, thời điểm và mối liên hệ ban đầu.
3. **Đánh dấu chưa xác minh:** không tự kết luận tài sản thuộc tổ chức hoặc thuộc quyền kiểm thử.
4. **Thông báo người điều phối:** gửi phát hiện cho đầu mối đánh giá hoặc chủ sở hữu phạm vi qua kênh đã thống nhất.
5. **Xác minh quyền và chủ sở hữu:** để người có thẩm quyền đối chiếu danh mục, hợp đồng và kiến trúc.
6. **Yêu cầu thay đổi phạm vi nếu cần:** chỉ tiếp tục sau khi có phê duyệt và tài liệu phạm vi được cập nhật.
7. **Lưu dấu vết quyết định:** ghi người phê duyệt, thời gian, điều kiện và phiên bản phạm vi mới.

Nếu phát hiện dấu hiệu rủi ro nghiêm trọng, hãy thông báo qua quy trình báo cáo khẩn cấp đã thống nhất. Việc báo cáo không tạo quyền thực hiện thêm các bước kiểm thử trên tài sản đó.

### Không mở rộng phạm vi theo quan hệ kỹ thuật

Một số tình huống thường dẫn tới mở rộng ngoài ý muốn:

- Một website chuyển hướng tới domain của bên thứ ba.
- Một bản ghi CNAME trỏ tới nền tảng cloud dùng chung.
- Một API trả về URL của dịch vụ khác.
- Một chứng thư TLS chứa nhiều tên miền.
- Một địa chỉ IP thuộc dải của CDN hoặc nhà cung cấp.
- Một tài khoản có thể nhìn thấy tenant hoặc workspace khác.

Những quan hệ này là manh mối để xác minh kiến trúc và quyền sở hữu. Chúng không phải sự cho phép để tiếp tục kiểm thử sang tài sản liên quan.

## 8. Kiểm soát phạm vi trong công cụ và quy trình kiểm thử

Phạm vi cần được phản ánh trong cấu hình vận hành, không chỉ nằm trong tài liệu.

### 8.1. Allowlist và denylist

- **Allowlist** xác định rõ các tài sản được phép đưa vào công cụ.
- **Denylist** xác định tài sản hoặc dải mục tiêu bị loại trừ rõ ràng.

Với hoạt động có rủi ro, cần cấu hình cả hai lớp và kiểm tra cách công cụ xử lý redirect, hostname phân giải sang IP mới, wildcard và địa chỉ dùng chung. Không giả định công cụ tự hiểu ranh giới pháp lý hoặc quyền sở hữu.

### 8.2. Kiểm tra trước khi thực thi

Trước mỗi đợt kiểm tra, xác nhận:

- Danh sách mục tiêu khớp với phiên bản phạm vi hiện hành.
- Tên miền và IP đã được phân loại, kể cả địa chỉ phân giải động.
- Tài sản bị loại trừ không xuất hiện trong danh sách chạy.
- Phương pháp, tốc độ và thời gian đúng với phê duyệt.
- Tài khoản và token sử dụng đúng tenant, vai trò và mục đích.
- Người điều phối và đầu mối dừng khẩn cấp sẵn sàng.

### 8.3. Kiểm soát khi công cụ tự động theo liên kết

Crawler, scanner và công cụ kiểm thử API có thể theo redirect, tải tài nguyên liên quan hoặc phát hiện endpoint mới. Cần giới hạn phạm vi hostname, tắt tự động theo liên kết ra ngoài khi không được phép và kiểm tra danh sách mục tiêu sau mỗi lần khám phá.

Không dùng kết quả tự động làm căn cứ duy nhất để mở rộng phạm vi. Mọi mục tiêu mới cần được xác minh và phê duyệt trước khi có tương tác chủ động.

### 8.4. Dừng và xử lý sự cố

Quy trình đánh giá cần có điều kiện dừng rõ ràng, chẳng hạn:

- Phát hiện mục tiêu nằm ngoài phạm vi.
- Có dấu hiệu truy cập nhầm dữ liệu hoặc tenant.
- Dịch vụ phản hồi bất thường hoặc có nguy cơ gián đoạn.
- Chủ sở hữu yêu cầu tạm dừng.
- Phạm vi, quyền ủy quyền hoặc điều kiện kiểm thử hết hiệu lực.

Khi dừng, ghi lại thời điểm, mục tiêu, thao tác gần nhất và người đã được thông báo. Chỉ tiếp tục sau khi nguyên nhân được xử lý và người có thẩm quyền xác nhận.

## 9. Quản lý thay đổi và ngoại lệ

Phạm vi có thể thay đổi khi tổ chức thêm domain, chuyển cloud, thay nhà cung cấp, mua lại công ty, ra mắt API hoặc kết thúc một dịch vụ. Mọi thay đổi ảnh hưởng tới quyền kiểm thử phải được ghi nhận có phiên bản.

Một yêu cầu mở rộng hoặc thu hẹp phạm vi nên nêu:

- Tài sản hoặc hoạt động cần thay đổi.
- Lý do và mục tiêu đánh giá.
- Chủ sở hữu và bên có quyền phê duyệt.
- Rủi ro vận hành, dữ liệu và bên thứ ba.
- Phương pháp, thời gian và giới hạn mới.
- Ngày hiệu lực và ngày hết hạn.
- Cập nhật allowlist, denylist và kế hoạch kiểm thử.

Không dùng email trao đổi không chính thức hoặc một phát hiện kỹ thuật làm căn cứ thay thế văn bản ủy quyền theo quy trình của tổ chức.

Ngoại lệ nên có thời hạn và người chịu trách nhiệm. Khi hết hạn, cần tự động đưa trạng thái về chờ rà soát hoặc loại bỏ quyền kiểm thử tương ứng cho tới khi được gia hạn hợp lệ.

## 10. Báo cáo độ bao phủ và điểm mù

Báo cáo kết quả phải trình bày rõ ranh giới đánh giá:

- Tổng số tài sản trong phạm vi theo từng loại.
- Số tài sản ngoài phạm vi và lý do loại trừ.
- Số tài sản có điều kiện hoặc chưa xác minh.
- Các phương pháp đã thực hiện và phương pháp bị giới hạn.
- Môi trường, thời gian và phiên bản phạm vi được sử dụng.
- Các phát hiện có liên quan tới tài sản ngoài phạm vi được ghi nhận qua quan sát thụ động hoặc thông tin từ chủ sở hữu.
- Rủi ro còn lại và hoạt động đánh giá bổ sung được đề xuất.

Không tính tài sản ngoài phạm vi là tài sản đã được kiểm thử. Cũng không kết luận một tài sản an toàn chỉ vì nó không xuất hiện trong kết quả. Báo cáo cần phân biệt rõ “không có phát hiện”, “không kiểm tra” và “chưa đủ bằng chứng”.

Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản đã phân loại | Mức độ hoàn thiện của việc xác định trạng thái phạm vi |
| Số tài sản chưa xác minh | Khối lượng cần làm rõ quyền sở hữu hoặc quyền kiểm thử |
| Số ngoại lệ còn hiệu lực | Các giới hạn đang được áp dụng |
| Ngoại lệ quá hạn rà soát | Quyết định loại trừ hoặc giới hạn chưa được xem xét lại đúng hạn |
| Số lần phát hiện mục tiêu ngoài phạm vi | Mức độ sai lệch giữa danh mục và môi trường quan sát |
| Thời gian xử lý yêu cầu thay đổi | Khả năng cập nhật phạm vi khi kiến trúc thay đổi |

Các chỉ số này cần được đọc cùng bối cảnh. Số tài sản ngoài phạm vi tăng có thể phản ánh việc kiểm kê tốt hơn hoặc thay đổi kiến trúc, không nhất thiết là mức bảo mật xấu đi.

## 11. Ví dụ thực tế: API của tổ chức gọi dịch vụ thanh toán bên ngoài

Một nhóm bảo mật được ủy quyền đánh giá cổng khách hàng và API của tổ chức. Trong lúc lập bản đồ luồng dữ liệu, nhóm phát hiện API gửi yêu cầu tới một domain của nhà cung cấp thanh toán. Domain này không có trong danh sách phạm vi.

Cách xử lý:

1. Nhóm ghi nhận hostname, endpoint gọi đi và thời điểm quan sát từ log hoặc tài liệu kiến trúc đã được phép sử dụng.
2. Nhóm đánh dấu domain nhà cung cấp là chưa xác minh hoặc ngoài phạm vi theo tài liệu hiện hành.
3. Nhóm không quét domain, thử đăng nhập, gửi payload kiểm thử hoặc đánh giá hạ tầng của nhà cung cấp.
4. Người điều phối xác nhận domain thuộc nhà cung cấp thanh toán và kiểm tra hợp đồng, điều khoản kiểm thử.
5. Trong phạm vi hiện tại, nhóm tiếp tục đánh giá cách ứng dụng của tổ chức xác thực yêu cầu, quản lý khóa API, giới hạn quyền và xử lý phản hồi từ nhà cung cấp, nếu các hoạt động này đã được cho phép.
6. Nếu cần kiểm thử trực tiếp dịch vụ bên ngoài, tổ chức yêu cầu ủy quyền riêng từ nhà cung cấp và cập nhật phạm vi.
7. Báo cáo ghi rõ phần tích hợp đã được xem xét, phần hạ tầng nhà cung cấp chưa được kiểm thử và rủi ro còn lại.

Ví dụ này cho thấy có thể đánh giá một ranh giới tích hợp từ phía hệ thống thuộc quyền kiểm soát của tổ chức mà không vượt qua ranh giới quyền kiểm thử.

## 12. Checklist xác nhận phạm vi

Trước khi bắt đầu và trong mỗi lần thay đổi hoạt động đánh giá, hãy kiểm tra:

- [ ] Có mục tiêu, pháp nhân ủy quyền và người phê duyệt rõ ràng.
- [ ] Danh sách tài sản trong phạm vi có định danh cụ thể và phiên bản.
- [ ] Tài sản ngoài phạm vi có lý do, owner và điều kiện rà soát.
- [ ] Tài sản có điều kiện được ghi rõ giới hạn về phương pháp, thời gian hoặc quyền.
- [ ] Tài sản chưa xác minh được giữ ở trạng thái chờ xác nhận.
- [ ] Domain, IP, cloud tenant, ứng dụng, API và danh tính được phân loại riêng.
- [ ] Tài sản của khách hàng, nhà cung cấp và hạ tầng dùng chung được xử lý đúng quyền.
- [ ] Dữ liệu được phép sử dụng và dữ liệu bị loại trừ đã được xác định.
- [ ] Allowlist, denylist và cấu hình công cụ khớp với tài liệu phạm vi.
- [ ] Redirect, DNS động và cơ chế tự động khám phá không mở rộng mục tiêu ngoài ý muốn.
- [ ] Có đầu mối và điều kiện dừng khi phát hiện mục tiêu ngoài phạm vi.
- [ ] Yêu cầu thay đổi có phê duyệt và được ghi vào phiên bản mới.
- [ ] Báo cáo phân biệt tài sản đã kiểm thử, bị loại trừ và chưa xác minh.
- [ ] Ngoại lệ có ngày hết hạn và được rà soát đúng lịch.

## 13. Những sai lầm thường gặp

**Coi mọi tài sản cùng tên thương hiệu đều thuộc phạm vi:** thương hiệu có thể được sử dụng bởi nhiều pháp nhân, đối tác hoặc nhà cung cấp. Cần xác minh quyền sở hữu và ủy quyền.

**Coi phát hiện DNS là sự cho phép:** DNS, chứng thư và dữ liệu công khai chỉ là nguồn khám phá. Chúng không chứng minh quyền kiểm thử.

**Chỉ ghi hostname mà không ghi phương pháp:** một tài sản có thể được phép kiểm tra cấu hình nhưng không được phép kiểm thử tải hoặc khai thác. Phải ghi cả giới hạn hoạt động.

**Dùng denylist thay cho phạm vi rõ ràng:** denylist có thể thiếu mục tiêu mới hoặc không xử lý được redirect và IP dùng chung. Allowlist có giới hạn rõ ràng cần được ưu tiên và kiểm tra cùng denylist.

**Không cập nhật khi kiến trúc thay đổi:** tài sản mới, nhà cung cấp mới hoặc việc chuyển môi trường có thể làm phạm vi cũ không còn chính xác.

**Gộp tài sản chưa xác minh vào danh sách được phép:** điều này biến sự không chắc chắn thành quyền kiểm thử không có căn cứ.

**Báo cáo tài sản ngoài phạm vi như đã đánh giá:** điều này làm sai lệch độ bao phủ và khiến người đọc hiểu nhầm về mức độ bảo đảm.

## 14. Kết luận

Tài sản ngoài phạm vi là một phần thiết yếu của quản lý attack surface vì nó xác định giới hạn quyền và giới hạn tác động của hoạt động đánh giá. Ranh giới cần được xác định theo pháp nhân, quyền sở hữu, hạ tầng, ứng dụng, danh tính, dữ liệu, phương pháp và thời gian.

Một quy trình tốt phải ghi rõ lý do loại trừ, người phê duyệt, thời hạn, biện pháp thay thế và cách xử lý khi phát hiện tài sản mới. Khi phạm vi thay đổi, danh sách tài sản, cấu hình công cụ và báo cáo cần được cập nhật đồng bộ. Nhờ vậy, hoạt động đánh giá có thể tập trung vào đúng tài sản được phép, bảo vệ hệ thống liên quan và phản ánh trung thực những gì đã được kiểm tra.

## Thuật ngữ cần nhớ

- **Out-of-scope asset:** tài sản không được phép kiểm thử trong hoạt động đánh giá hiện tại.
- **Scope boundary:** ranh giới xác định tài sản, phương pháp, danh tính, dữ liệu và thời gian được phép.
- **Authorization:** sự ủy quyền hợp lệ từ chủ thể có thẩm quyền.
- **Allowlist:** danh sách mục tiêu được phép đưa vào hoạt động kiểm thử.
- **Denylist:** danh sách mục tiêu hoặc hoạt động bị loại trừ.
- **Conditional scope:** phạm vi chỉ được phép khi đáp ứng điều kiện cụ thể.
- **Shared infrastructure:** hạ tầng dùng chung giữa nhiều tenant hoặc tổ chức.
- **Scope change:** thay đổi phạm vi có phê duyệt và được ghi nhận theo phiên bản.

