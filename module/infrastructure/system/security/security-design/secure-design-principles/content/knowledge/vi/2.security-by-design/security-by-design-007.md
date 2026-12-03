# Đánh đổi bảo mật với chức năng

Trong **security by design**, nhóm phát triển đưa yêu cầu an toàn vào quyết định sản phẩm và kiến trúc ngay từ khi hình thành tính năng. Trên thực tế, nhiều tính năng hữu ích lại mở rộng phạm vi truy cập, số điểm tích hợp, lượng dữ liệu được lưu hoặc số thao tác mà người dùng có thể thực hiện. Một kiểm soát bảo mật quá cứng nhắc cũng có thể làm giảm khả năng sử dụng, khiến quy trình chậm hoặc buộc người dùng tìm đường vòng kém an toàn.

Vì vậy, **đánh đổi bảo mật với chức năng** là quá trình lựa chọn cách cung cấp giá trị nghiệp vụ trong một giới hạn rủi ro đã được xác định, chứ không phải tùy tiện loại bỏ kiểm soát để làm tính năng chạy được. Mục tiêu là trả lời có căn cứ: *tính năng nào cần thiết, tài sản nào có thể bị ảnh hưởng, có những phương án thiết kế nào, mỗi phương án mang lại giá trị gì, rủi ro còn lại thuộc về ai và được kiểm chứng như thế nào?*

Bài học đặt việc đánh đổi trong bối cảnh các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống**.

## 1. Nhìn đúng về xung đột giữa bảo mật và chức năng

**Chức năng** mô tả hệ thống cho phép người dùng hợp lệ thực hiện việc gì: xuất báo cáo, chia sẻ tệp, đăng nhập ngoại tuyến, đồng bộ dữ liệu hoặc gọi API số lượng lớn. **Bảo mật** là các thuộc tính cần duy trì khi cung cấp những chức năng đó, thường thể hiện qua ba mục tiêu:

- **Confidentiality (bí mật):** không để người hoặc dịch vụ không có quyền đọc dữ liệu.
- **Integrity (toàn vẹn):** dữ liệu và thao tác không bị tạo, sửa, xóa hoặc dùng sai quy tắc ngoài thẩm quyền.
- **Availability (sẵn sàng):** người dùng hợp lệ có thể dùng dịch vụ với mức chất lượng đã cam kết.

Những thuộc tính này có thể hỗ trợ nhau. Chẳng hạn, cơ chế **idempotency** giúp người dùng gửi lại một lệnh sau lỗi mạng mà không ghi trùng giao dịch: chức năng ổn định hơn và dữ liệu toàn vẹn hơn. Xác thực một lần (SSO) với phiên đăng nhập được quản lý đúng cách có thể vừa giảm mật khẩu phải nhớ, vừa tập trung việc thu hồi quyền.

Tuy nhiên, vẫn tồn tại những đánh đổi thực tế:

| Nhu cầu chức năng | Kiểm soát bảo mật liên quan | Căng thẳng cần giải quyết |
|---|---|---|
| Đăng nhập nhanh, ít bước | Xác thực đa yếu tố, kiểm tra thiết bị, thời hạn phiên | Bước xác minh thêm tạo ma sát; bỏ xác minh ở thao tác nhạy cảm làm tăng rủi ro chiếm tài khoản. |
| Tìm kiếm tức thì trên dữ liệu riêng tư | Phân quyền theo bản ghi, kiểm soát chỉ mục và cache | Kết quả nhanh có thể trả nhầm bản ghi nếu bộ lọc quyền áp dụng sau khi truy vấn. |
| Xuất và chia sẻ báo cáo | Hạn chế dữ liệu, xác thực, giới hạn người nhận và thời hạn liên kết | Xuất càng dễ, nguy cơ lộ dữ liệu hàng loạt càng lớn. |
| API xử lý tải lớn | Rate limiting, quota, kiểm tra đầu vào, chống lạm dụng | Giới hạn thô có thể chặn cả lưu lượng hợp lệ. |
| Ứng dụng hoạt động khi mất mạng | Quản lý khóa, thu hồi quyền, kiểm tra toàn vẹn và đồng bộ | Dữ liệu offline có thể cũ, thiết bị mất cắp hoặc tài khoản vừa bị thu hồi quyền. |
| Triển khai và vận hành nhanh | Phân quyền thay đổi cấu hình, phê duyệt, lưu vết | Quy trình kiểm soát thiếu tự động hóa làm chậm phát hành; bỏ kiểm soát tăng khả năng lỗi và bị chiếm quyền. |

**Lưu ý:** không có công thức “70% bảo mật, 30% chức năng”. Chức năng và rủi ro phải được mô tả qua tình huống thực, mức ảnh hưởng, khả năng xảy ra, yêu cầu pháp lý và trải nghiệm của người dùng hợp lệ.

## 2. Phân biệt ràng buộc an toàn với lựa chọn có thể tối ưu

Một cuộc thảo luận thiết kế tốt nên tách hai loại quyết định.

**Ràng buộc an toàn bắt buộc (security invariants)** là những điều hệ thống cần giữ đúng bất kể tính năng hay khi xảy ra lỗi. Ví dụ:

1. Người dùng tenant A không được đọc, sửa hoặc xuất dữ liệu của tenant B nếu không có ủy quyền hợp lệ.
2. Lệnh chuyển tiền không được thực thi khi chưa xác thực được quyền của người gửi.
3. Bí mật truy cập, token và khóa không được đưa vào log hoặc phản hồi lỗi.
4. Dữ liệu nhạy cảm không được tự động công khai chỉ vì người tạo quên chọn cấu hình riêng tư.
5. Cơ chế quản trị khẩn cấp phải có phạm vi, điều kiện kích hoạt và kiểm toán xác định trước.

Các ràng buộc này nên được thể hiện bằng **test chấp nhận, policy và kiểm tra kiến trúc**. Nếu một phương án vi phạm chúng, nhóm cần đổi thiết kế hoặc thu hẹp phạm vi chức năng. Không nên coi việc bỏ kiểm tra phân quyền là “tối ưu hiệu năng”.

**Những yếu tố có thể điều chỉnh** gồm thời điểm yêu cầu xác minh bổ sung, số bản ghi được xuất mỗi lượt, thời gian lưu cache, độ trễ chấp nhận được, cách phân trang, mức quota theo gói dịch vụ, hình thức phê duyệt hoặc cách xử lý thao tác ít rủi ro khi phụ thuộc lỗi. Chúng cho phép tối ưu trải nghiệm khi vẫn giữ nguyên các ràng buộc an toàn.

Ví dụ, nếu tải trang báo cáo chậm vì phải lọc dữ liệu theo quyền, có thể tối ưu truy vấn, tạo chỉ mục có phân tách tenant hoặc cache theo phạm vi quyền. Việc tải toàn bộ dữ liệu của mọi tenant rồi lọc bằng JavaScript trong trình duyệt không bảo đảm bí mật, dù giao diện hiển thị trông đúng.

## 3. Những nguyên tắc giúp đánh đổi có kiểm soát

### 3.1. Đặc quyền tối thiểu và phân chia phạm vi

Mỗi người dùng, dịch vụ và tiến trình chỉ có quyền cần cho tác vụ của họ. **Quyền xem** không mặc nhiên bao gồm **quyền tải xuống toàn bộ**; quyền xuất báo cáo của một nhóm cũng không áp dụng cho tất cả tenant.

Khi thêm chức năng mới, nên chọn quyền rõ nghĩa như **reports.view**, **reports.export** và **reports.share** thay vì dùng một quyền quản trị chung. Tài khoản hệ thống xử lý export chỉ đọc những tập dữ liệu cần thiết và chỉ ghi đến kho tạm được giới hạn quyền.

### 3.2. Mặc định an toàn và đồng ý tường minh

Tính năng chia sẻ nên mặc định ở trạng thái **riêng tư**. Muốn công khai dữ liệu, cấp quyền bên ngoài hoặc bật xuất hàng loạt phải là quyết định được hiển thị rõ, kiểm tra quyền và ghi nhận phù hợp. Mặc định an toàn làm giảm nguy cơ do người dùng không hiểu hết tùy chọn.

### 3.3. Phòng vệ chiều sâu

Một lớp kiểm tra không đủ để thay thế những lớp khác. Ví dụ, UI ẩn nút “Xuất” đối với người không có quyền là tiện ích trải nghiệm, nhưng **API vẫn phải kiểm tra quyền**; worker xuất tệp cần giới hạn nguồn dữ liệu; kho tệp cần chính sách truy cập và vòng đời xóa. Khi một kiểm soát thất bại, các lớp còn lại hạn chế tác động.

### 3.4. Thu nhỏ bề mặt tấn công

Mỗi API, loại token, endpoint debug, quyền tích hợp hay bản sao dữ liệu tạo thêm điểm cần bảo vệ. Chỉ công khai giao diện thật sự cần cho tính năng; loại bỏ endpoint cũ khi thay thế, giới hạn quyền cài đặt tích hợp, tránh sao chép dữ liệu nhạy cảm sang các hệ thống phân tích không cần thiết.

### 3.5. Lỗi phải được xử lý theo hướng an toàn

Khi dịch vụ phân quyền không phản hồi, ứng dụng **không tự suy diễn thành “được phép”**. Với thao tác nhạy cảm, nó phải từ chối hoặc tạm hoãn theo quy tắc thiết kế. Khả dụng có thể được cải thiện bằng dự phòng, timeout, giám sát và chế độ suy giảm chức năng phù hợp.

Ví dụ, khi kiểm tra quyền xuất dữ liệu thất bại, vẫn có thể cho xem phần nội dung công khai đã xác minh nhưng không được mở xuất dữ liệu cá nhân. Cơ chế *break-glass* cho trường hợp khẩn cấp nếu cần phải được thiết kế riêng, phê duyệt, giới hạn, ghi vết và rà soát.

## 4. Quy trình ra quyết định đánh đổi trước khi triển khai

Có thể áp dụng quy trình bảy bước cho một tính năng mới hoặc thay đổi kiến trúc.

1. **Nêu mục tiêu nghiệp vụ và hành vi hợp lệ.** Ai dùng? Để làm gì? Mức hoàn thành tối thiểu là gì? Ví dụ: “Nhân viên tài chính được xuất báo cáo doanh thu của đúng tổ chức họ phụ trách”.
2. **Lập bản đồ dữ liệu, luồng xử lý và ranh giới tin cậy.** Dữ liệu đi qua trình duyệt, API, dịch vụ nền, kho tạm, email hay đối tác nào? Ở mỗi điểm ai xác thực và ai kiểm tra quyền?
3. **Xác định tài sản, mối đe dọa và tác động C/I/A.** Ví dụ: kẻ dùng tài khoản bị chiếm quyền xuất dữ liệu hàng loạt; nhân viên dùng tham số tenant khác; liên kết tải xuống bị chuyển tiếp; dịch vụ export bị nghẽn.
4. **Đặt các ràng buộc an toàn trước khi so sánh giải pháp.** Chẳng hạn luôn kiểm tra quyền theo đối tượng, không xuất trường dữ liệu bị cấm và không lưu tệp mãi mãi.
5. **Tạo nhiều phương án có thể thực thi.** Xem trực tiếp trên giao diện, xuất đồng bộ giới hạn bản ghi, xuất nền có quota và thời hạn, báo cáo tổng hợp ẩn danh hoặc áp dụng bước xác minh bổ sung theo độ nhạy cảm.
6. **So sánh giá trị, chi phí và rủi ro còn lại.** Xem nguy cơ lộ/sửa dữ liệu, tải hệ thống, thao tác người dùng, chi phí vận hành, khả năng phát hiện và khắc phục. Ghi rõ giả định, người chịu trách nhiệm và thời điểm xem lại.
7. **Kiểm chứng và theo dõi sau phát hành.** Kiểm thử truy cập trái phép, quá tải, retry, lỗi phụ thuộc, thu hồi quyền và xóa dữ liệu; đo thời gian đáp ứng, tỷ lệ chặn nhầm và các dấu hiệu lạm dụng.

Sơ đồ quyết định mức cao:

~~~mermaid
flowchart TD
    A["Đề xuất tính năng"] --> B["Xác định tài sản, người dùng và luồng dữ liệu"]
    B --> C["Đặt các ràng buộc an toàn"]
    C --> D{"Phương án giữ đúng mọi ràng buộc?"}
    D -- "Không" --> E["Đổi hoặc thu hẹp phương án"]
    E --> D
    D -- "Có" --> F["Đánh giá giá trị, tác động và rủi ro còn lại"]
    F --> G{"Rủi ro còn lại được chấp nhận đúng thẩm quyền?"}
    G -- "Chưa" --> H["Thêm kiểm soát hoặc điều chỉnh phạm vi"]
    H --> F
    G -- "Có" --> I["Kiểm thử cả luồng bình thường và khi lỗi"]
    I --> J{"Kiểm thử đạt?"}
    J -- "Không" --> H
    J -- "Có" --> K["Triển khai, theo dõi, đánh giá lại"]
~~~

Với các rủi ro vượt ngưỡng đã quy định, **không nên xem việc “chấp nhận rủi ro” là giấy phép bỏ qua luật, hợp đồng hoặc ràng buộc bảo vệ dữ liệu bắt buộc**. Người có thẩm quyền chỉ có thể chấp nhận rủi ro thuộc phạm vi được giao và phải ghi lại căn cứ.

## 5. Ví dụ chi tiết: thêm chức năng xuất báo cáo CSV cho SaaS nhiều tenant

Giả sử nền tảng SaaS cho doanh nghiệp muốn bổ sung nút **“Xuất toàn bộ giao dịch ra CSV”**. Tính năng có lợi vì nhân viên kế toán cần phân tích ngoại tuyến, nhưng cũng tạo khả năng lấy dữ liệu hàng loạt ngoài giao diện được kiểm soát.

### 5.1. Xác định điểm cần bảo vệ

- **Tài sản:** giao dịch, thông tin khách hàng, mã định danh, dữ liệu được phân loại nhạy cảm.
- **Chủ thể:** nhân viên đã đăng nhập; admin của tenant; dịch vụ nền xuất tệp; hệ thống lưu tệp.
- **Ranh giới tin cậy:** trình duyệt → API → dịch vụ truy vấn → hàng đợi/worker → kho object storage → trình duyệt tải xuống.
- **Rủi ro chính:** IDOR/BOLA, export sai tenant, mất token, quyền được thu hồi trong lúc job chạy, URL tải xuống bị phát tán, tệp lưu quá hạn, xuất quá nhiều gây nghẽn tài nguyên.

### 5.2. So sánh các phương án

| Phương án | Giá trị chức năng | Rủi ro/chi phí | Đánh giá |
|---|---|---|---|
| Trả mọi bản ghi trực tiếp qua API không giới hạn | Triển khai nhanh; tải một lần. | Dễ nghẽn, dữ liệu lớn, khó kiểm soát phát tán; rủi ro cao nếu bỏ sót phân quyền. | Không phù hợp với dữ liệu nhạy cảm quy mô lớn. |
| Chỉ xem/phân trang trong UI | Ít dữ liệu rời khỏi hệ thống; bảo vệ được phạm vi xem. | Không đáp ứng đủ nhu cầu phân tích ngoại tuyến. | Có ích cho người chỉ cần xem; chưa giải quyết yêu cầu export. |
| Xuất có chọn lọc trường, kiểm tra quyền và quota | Hỗ trợ nhu cầu chính với khối lượng được kiểm soát. | Cần thiết kế quyền export, lọc dữ liệu, giới hạn tải, giám sát. | Phương án nền tảng hợp lý. |
| Xuất bất đồng bộ, lưu tệp tạm, tải bằng quyền giới hạn | Chịu tải tốt hơn, có trạng thái tiến độ và khả năng retry. | Phát sinh kho dữ liệu tạm, worker và vòng đời xóa; cần chống lộ link và thu hồi quyền. | Phù hợp khi dữ liệu lớn, nếu các lớp kiểm soát được triển khai đầy đủ. |

Một kiến trúc tham khảo:

~~~mermaid
flowchart LR
    U["Người dùng"] -->|"Yêu cầu export"| API["API: xác thực và kiểm tra quyền"]
    API --> Q["Hàng đợi export"]
    Q --> W["Worker: kiểm tra phạm vi dữ liệu"]
    W --> DB[("Dữ liệu theo tenant")]
    W --> TMP[("Kho tệp tạm")]
    U -->|"Yêu cầu tải"| DL["API cấp quyền tải"]
    DL -->|"kiểm tra lại quyền"| TMP
    DL -->|"Luồng tải được bảo vệ"| U
~~~

**Các kiểm soát tối thiểu theo luồng:**

1. **Tại API tạo job:** xác thực; kiểm tra quyền export và tenant trong dữ liệu định danh đáng tin cậy; lọc trường/loại dữ liệu cho phép; giới hạn số dòng, khoảng ngày và số job đồng thời. Tenant không được chỉ lấy từ tham số khách gửi rồi tin tưởng.
2. **Tại worker:** tiếp tục áp dụng truy vấn theo tenant và bộ lọc trường; dùng tài khoản cơ sở dữ liệu được cấp quyền tối thiểu; đặt thời gian xử lý và giới hạn tài nguyên.
3. **Khi quyền thay đổi:** xác định chính sách rõ ràng cho việc thu hồi trong lúc chờ/chạy job. Với dữ liệu nhạy cảm, nên kiểm tra lại quyền trước lúc bắt đầu xử lý và trước lúc cấp quyền tải; nếu đã thu hồi thì từ chối tải và thu dọn tệp. Cần xử lý trạng thái race bằng cơ chế phù hợp.
4. **Tại kho lưu trữ:** mặc định riêng tư, mã hóa phù hợp, chặn truy cập trực tiếp công khai, chính sách xóa sau thời hạn và hạn chế nhân bản. Nếu dùng URL ký sẵn thì TTL ngắn, quyền tối thiểu, phạm vi đối tượng cụ thể; lưu ý URL ký sẵn là *bearer credential*, ai có URL thường dùng được trong thời hạn. Với yêu cầu thu hồi tức thời, có thể cần tải qua API được xác thực thay vì chỉ dựa vào URL đã phát hành.
5. **Trong ghi log và giám sát:** lưu ai xuất, phạm vi dữ liệu, thời điểm, trạng thái, dung lượng và dấu hiệu bất thường; không ghi CSV, access token hay URL ký sẵn vào log.
6. **Với tính sẵn sàng:** job đi qua queue có quota, timeout và retry an toàn; hiển thị trạng thái “đang xử lý”, “hoàn thành”, “hết hạn”, “không đủ quyền”; không cho export chiếm tài nguyên làm đình trệ API chính.

Mẫu chính sách minh họa (giản lược, **không phải mã production**):

~~~javascript
function mayCreateExport(actor, request) {
  if (!actor || actor.status !== "active") return false;
  if (!actor.permissions.includes("reports.export")) return false;
  if (actor.tenantId !== request.tenantId) return false;
  if (!request.allowedFields.every(f => actor.exportableFields.includes(f))) {
    return false;
  }
  if (request.rowLimit > actor.maxExportRows || request.rowLimit <= 0) {
    return false;
  }
  return true;
}

// Khi cấp quyền tải: xác thực lại người yêu cầu,
// tenant, quyền export hiện tại và quyền sở hữu job;
// không coi việc biết jobId là đủ quyền.
~~~

Đoạn code trên chỉ thể hiện nguyên tắc **deny by default** và kiểm tra quyền theo tài nguyên. Thực tế cần thêm xác thực nguồn thông tin actor, kiểm tra cấu trúc dữ liệu, quyền theo từng bản ghi, tính nhất quán của dữ liệu, phân biệt người khởi tạo với người được chia sẻ và xử lý cạnh tranh.

### 5.3. Đánh đổi trong trường hợp dịch vụ phân quyền gián đoạn

Nếu người dùng bấm “Tải CSV” nhưng hệ thống không xác minh được quyền, không thể suy luận rằng người đó vẫn có quyền từ lần truy cập trước. Trả lỗi tạm thời, để job ở trạng thái có thể thử lại và chỉ cấp quyền tải sau khi kiểm tra được là thiết kế an toàn hơn. Để giảm ảnh hưởng chức năng, có thể dự phòng dịch vụ phân quyền hoặc giữ bộ nhớ đệm quyết định với điều kiện hiệu lực, khả năng thu hồi và mức độ nhạy cảm được đánh giá trước; cache không được dùng như quyền vô thời hạn.

### 5.4. Tiêu chí chấp nhận

- Người dùng tenant A **không thể** tạo hoặc tải bản export dữ liệu tenant B dù sửa tenantId, jobId hay URL.
- Người không có quyền export không thể dùng API trực tiếp dù UI đã ẩn nút.
- Khi quyền bị thu hồi, hành vi của job đang chờ, đang chạy, đã hoàn thành và link đã cấp được định nghĩa và kiểm thử.
- Tệp tạm hết hạn đúng chính sách; các bản sao và log không làm lộ dữ liệu.
- Export lớn không khiến chức năng tra cứu thông thường vượt ngưỡng lỗi/độ trễ được cam kết.
- Khi một job lỗi hoặc được retry, dữ liệu không bị trộn tenant, không tạo tệp sai phạm vi và không mất khả năng điều tra qua audit.

## 6. Các tình huống đánh đổi thường gặp và cách xử lý

### 6.1. MFA làm thao tác đăng nhập chậm

Yêu cầu MFA cho mọi màn hình, mọi lần chuyển trang có thể làm tăng việc xác minh lặp. Giải pháp không nhất thiết là tắt MFA: xem xét phiên đăng nhập an toàn, xác thực chống phishing cho người dùng phù hợp, xác minh tăng cường (*step-up authentication*) tại thao tác nhạy cảm và phương án khôi phục tài khoản được kiểm soát. Tránh hạ chuẩn bảo vệ khi người dùng chỉ cần một luồng ít bước hơn.

**Cần kiểm chứng:** tỷ lệ đăng nhập thành công, thời gian xác thực, số lần xác minh lại, độ an toàn của khôi phục tài khoản, khả năng chặn thao tác nguy hiểm nếu thiếu xác minh.

### 6.2. Rate limiting chặn nhầm khách hàng hợp lệ

Giới hạn cố định theo IP có thể chặn nhiều khách hợp lệ cùng NAT hoặc cho kẻ tấn công chia lưu lượng qua nhiều IP. Có thể giới hạn theo nhiều chiều như tài khoản, tenant, loại endpoint và chi phí xử lý; kết hợp quota theo hợp đồng, hàng đợi, backpressure và trả HTTP 429 kèm hướng dẫn retry thích hợp. Các thao tác nặng cần ngân sách riêng để không làm nghẽn đăng nhập hay đọc dữ liệu cơ bản.

**Cần kiểm chứng:** tỷ lệ chặn nhầm, tải hệ thống khi bị lạm dụng, độ trễ người dùng hợp lệ và khả năng giữ dịch vụ cốt lõi.

### 6.3. Offline mode so với thu hồi quyền

Chức năng ngoại tuyến hữu ích cho nhân viên hiện trường nhưng thiết bị có thể mất cắp và quyền có thể bị thu hồi khi không có kết nối. Cần phân loại dữ liệu nào được lưu offline, mã hóa và bảo vệ khóa theo nền tảng, giới hạn thời gian sử dụng, chọn thao tác có thể ghi tạm và xác minh lại khi đồng bộ. Không nên cho phép thao tác tiền tệ rủi ro cao được coi là thành công cuối cùng chỉ từ một trạng thái offline mà máy chủ chưa phê duyệt.

**Cần kiểm chứng:** mất thiết bị, tài khoản bị thu hồi khi offline, xung đột đồng bộ, dữ liệu lưu cục bộ bị sao chép, lỗi kết nối kéo dài.

### 6.4. Audit log so với hiệu năng và quyền riêng tư

Ghi quá ít khiến không điều tra được hành vi; ghi nguyên payload nhạy cảm lại gây lộ dữ liệu qua log. Nên thiết kế sự kiện kiểm toán có cấu trúc, mã định danh liên kết, sự kiện cấp quyền/thay đổi dữ liệu quan trọng; lọc hoặc mã hóa các trường cần thiết và bảo vệ tính toàn vẹn log. Với yêu cầu kiểm toán bắt buộc, cách hệ thống ứng xử khi audit pipeline lỗi phải được quyết định dựa trên hậu quả nghiệp vụ; hàng đợi và lưu bền cục bộ có thể giảm gián đoạn mà vẫn bảo toàn dấu vết.

**Cần kiểm chứng:** có đủ bằng chứng điều tra, không lộ bí mật, không mất sự kiện bắt buộc khi tải cao hoặc thành phần log bị lỗi.

## 7. Đánh giá đánh đổi bằng rủi ro và bằng chứng

Một bảng so sánh định tính thường dễ đánh giá hơn một “điểm bảo mật” vô căn cứ. Ví dụ cho tính năng export:

| Tiêu chí | Export trực tiếp không giới hạn | Export có quyền, quota và job nền |
|---|---|---|
| Đáp ứng nhu cầu phân tích dữ liệu | Cao | Cao; có độ trễ chờ job |
| Nguy cơ lộ dữ liệu hàng loạt khi tài khoản bị chiếm | Cao | Giảm nhờ giới hạn phạm vi, xác minh tăng cường khi cần và giám sát |
| Nguy cơ gây nghẽn DB/API | Cao | Giảm nhờ quota, queue, tách tài nguyên |
| Công sức phát triển/vận hành | Thấp ban đầu | Cao hơn do worker, lifecycle và audit |
| Khả năng thu hồi quyền khi đang xử lý | Khó kiểm soát | Có thể thiết kế rõ ở từng giai đoạn |
| Rủi ro còn lại | Cần làm rõ; có thể vượt ngưỡng | Vẫn tồn tại nếu tài khoản hợp lệ bị chiếm hoặc tệp bị phát tán |

Khi đánh giá rủi ro:

- **Khả năng xảy ra** phải dựa trên bối cảnh: mức phơi lộ của API, số người có quyền, đường tấn công và các kiểm soát đang hoạt động.
- **Mức tác động** phải tính đến số lượng dữ liệu, mức nhạy cảm, tài chính, khách hàng và thời gian phục hồi; không chỉ khả năng bị khai thác kỹ thuật.
- **Rủi ro còn lại** là rủi ro sau kiểm soát, phải có chủ sở hữu, giả định, thời hạn xem xét và quyết định rõ ràng.
- **Chi phí chức năng** phải có thước đo như tỷ lệ hoàn thành tác vụ, thời gian chờ, tỷ lệ từ chối nhầm, chi phí tính toán hoặc công sức hỗ trợ.
- **Chất lượng bằng chứng** quan trọng hơn con số xếp hạng: kết quả test cross-tenant, đo tải, diễn tập sự cố và review quyền đáng tin hơn khẳng định “phương án này an toàn”.

Một số quyết định có thể bị ràng buộc bởi luật, hợp đồng hoặc chính sách nội bộ. Việc chấp nhận rủi ro không loại bỏ các nghĩa vụ đó.

## 8. Mẫu ghi lại quyết định kiến trúc (ADR)

Một **Architecture Decision Record** ngắn giúp người đánh giá hiểu tại sao nhóm chọn một mức đánh đổi nhất định và điều kiện phải xem xét lại.

~~~text
ADR: Xuất báo cáo CSV cho tenant

Mục tiêu chức năng:
  Nhân viên có quyền tải báo cáo giao dịch cho tenant của mình.

Tài sản / ranh giới tin cậy:
  Dữ liệu giao dịch; browser, API, worker, DB, object storage.

Ràng buộc an toàn:
  Không export chéo tenant; không bỏ kiểm tra quyền;
  không công khai tệp; không để token/dữ liệu nhạy cảm trong log.

Các phương án:
  A. Export đồng bộ không giới hạn
  B. Export nền có quota, phân quyền và tệp tạm
  C. Chỉ xem trên UI

Lựa chọn và lý do:
  B đáp ứng khối lượng báo cáo, kiểm soát phạm vi và tải hệ thống.

Tác động chức năng:
  Phải chờ job; UI cần trạng thái tiến độ và tải lại.

Rủi ro còn lại:
  Tài khoản có quyền bị chiếm có thể yêu cầu export trong quota;
  URL hoặc tệp sau khi tải vẫn có nguy cơ bị phát tán.

Kiểm soát và bằng chứng:
  Phân quyền theo tenant/tài nguyên; quota; TTL;
  test IDOR, thu hồi quyền, chống nghẽn và xóa tệp.

Chủ sở hữu / thời điểm xem lại:
  Product owner + security owner; xem lại khi tăng quota,
  mở chia sẻ bên ngoài hoặc thay đổi loại dữ liệu.
~~~

ADR không thay thế việc kiểm thử, phê duyệt hay vận hành an toàn. Giá trị của nó là liên kết **quyết định → giả định → rủi ro → kiểm soát → bằng chứng** để nhóm sau này có thể xem lại khi bối cảnh thay đổi.

## 9. Câu hỏi tự kiểm tra thiết kế

1. Nếu tính năng xuất hàng loạt làm lộ dữ liệu ngoài tenant, đó là lỗi ở UI, API, worker hay kho tệp? Ở tầng nào phải đặt kiểm soát?
2. Một API cần tăng thông lượng gấp 10 lần. Có thể đổi kiến trúc truy vấn, caching, phân vùng và quota thế nào để vẫn giữ kiểm tra quyền?
3. Dịch vụ phân quyền bị lỗi lúc người dùng thực hiện thao tác nhạy cảm. Những chức năng ít rủi ro nào có thể giữ hoạt động mà không biến lỗi thành quyền truy cập?
4. Khi sản phẩm yêu cầu offline mode, dữ liệu nào được lưu cục bộ, ai giữ khóa và thiết kế xử lý thu hồi quyền ra sao?
5. Những yêu cầu nào là ràng buộc an toàn không thể bỏ qua, những yêu cầu nào được điều chỉnh để giảm ma sát? Ai có thẩm quyền chấp nhận rủi ro còn lại?
6. Nếu kiểm soát mới làm giảm tỷ lệ hoàn thành tác vụ, chỉ số nào chứng minh nguyên nhân? Có lựa chọn khác vẫn giữ nguyên mức bảo vệ không?

**Kết luận:** Đánh đổi bảo mật với chức năng là một hoạt động thiết kế có cấu trúc. Cần xác định hành vi người dùng hợp lệ, tài sản và ranh giới tin cậy; giữ các ràng buộc an toàn như phân quyền, đặc quyền tối thiểu và mặc định an toàn; so sánh các phương án theo giá trị, rủi ro và chi phí; cuối cùng kiểm thử cả tình huống bình thường lẫn khi lỗi. Cách làm đó giúp sản phẩm mang lại giá trị sử dụng mà vẫn hạn chế bề mặt tấn công và bảo vệ hệ thống ngay từ kiến trúc.
