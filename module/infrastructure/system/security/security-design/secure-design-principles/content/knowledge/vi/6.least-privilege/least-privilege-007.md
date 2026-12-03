# Quyền đọc, ghi, thực thi và quản trị

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt chính xác **quyền đọc (read)**, **ghi (write)**, **thực thi (execute)** và **quản trị (administer)** đối với dữ liệu, API, hệ điều hành, cơ sở dữ liệu và hạ tầng.
- Giải thích vì sao cấp thừa dù chỉ một loại quyền có thể làm tăng bề mặt tấn công và phạm vi ảnh hưởng khi tài khoản hoặc dịch vụ bị chiếm.
- Thiết kế quyền theo **chủ thể – hành động – tài nguyên – điều kiện** với nguyên tắc đặc quyền tối thiểu (*least privilege*).
- Phân tích ranh giới tin cậy giữa người dùng, API, worker, kho dữ liệu và người vận hành; lựa chọn cơ chế giới hạn quyền tại đúng lớp.
- Viết ma trận quyền, nhận diện nguy cơ leo thang quyền và đề xuất kiểm thử xác minh những thao tác **phải bị từ chối**.

## 1. Least privilege bắt đầu từ câu hỏi ai được làm gì

**Nguyên tắc đặc quyền tối thiểu (least privilege)** yêu cầu mỗi người dùng, ứng dụng, tiến trình và danh tính dịch vụ chỉ nhận **những quyền cần thiết để hoàn thành nhiệm vụ được ủy quyền**, trên **đúng phạm vi tài nguyên**, trong **khoảng thời gian phù hợp**. Một quyền hữu ích cho nhiệm vụ A không tự động cần thiết cho nhiệm vụ B.

Ví dụ, một dịch vụ tạo báo cáo cần đọc các bản ghi đã được phép truy cập và ghi tệp báo cáo vào một vùng đầu ra. Dịch vụ này không mặc nhiên cần quyền xóa dữ liệu gốc, thực thi lệnh hệ thống tùy ý, thay đổi chính sách IAM hoặc cấp quyền cho người khác. Nếu cùng một service account có thể làm tất cả những việc đó, việc chiếm được dịch vụ tạo báo cáo sẽ tạo hậu quả lớn hơn nhiều so với chức năng mà nó được giao.

Để thảo luận quyền một cách cụ thể, trước tiên hãy tách bốn nhóm hành động:

| Nhóm quyền | Ý nghĩa thông thường | Ví dụ hợp lệ | Rủi ro khi cấp quá rộng |
| --- | --- | --- | --- |
| **Read – Đọc** | Xem, lấy hoặc trích xuất nội dung hay metadata được bảo vệ | Người dùng đọc tài liệu của mình | Lộ bí mật, dữ liệu khách hàng, khóa, báo cáo nội bộ |
| **Write – Ghi** | Tạo hoặc thay đổi dữ liệu và trạng thái; tùy hệ thống gồm cả xóa | Người dùng chỉnh sửa tài liệu được giao | Sửa số liệu, chèn nội dung độc hại, hủy dữ liệu, thay quyền sở hữu |
| **Execute – Thực thi** | Kích hoạt một chương trình, lệnh, job hoặc hành động nghiệp vụ | Worker chạy job tổng hợp báo cáo | Chạy mã độc, kích hoạt thao tác có tác dụng phụ, lạm dụng tài nguyên |
| **Administer – Quản trị** | Thay cấu hình, chính sách, vai trò, khóa, danh tính hoặc quyền của người khác | Quản trị viên cấp vai trò cho thành viên được duyệt | Leo thang đặc quyền, bỏ cơ chế bảo vệ, mở truy cập toàn hệ thống |

**Lưu ý quan trọng:** Đây là bốn *nhóm tư duy*, không phải bốn quyền chuẩn được mọi công nghệ triển khai giống nhau. Quyền `execute` của một tệp Linux, quyền gọi một API nghiệp vụ và quyền chạy stored procedure trong CSDL có ý nghĩa khác nhau. Quyền xóa có thể là hành động riêng biệt chứ không nằm trong `write`; quyền quản trị có thể được chia thành nhiều hành động độc lập. Luôn đọc định nghĩa quyền **của nền tảng cụ thể** trước khi áp dụng chính sách.

### Quyền cần đủ bốn thành phần

Một tuyên bố kiểu *người dùng có quyền đọc* vẫn thiếu thông tin. Cần làm rõ:

1. **Chủ thể (principal/subject):** ai hoặc danh tính máy nào được phép?
2. **Hành động (action):** đọc, cập nhật, tải, xuất, thực thi, xóa, thay quyền hay hành động cụ thể nào?
3. **Tài nguyên (resource):** chính xác bản ghi, tệp, dự án, bucket, bảng, tenant hay tập tài nguyên nào?
4. **Điều kiện (context/condition):** trong thời gian nào, trạng thái nào, thông qua ranh giới nào, có yêu cầu xác thực hoặc phê duyệt bổ sung không?

Ví dụ diễn đạt đủ rõ: *service account của worker xuất báo cáo được phép đọc các bản ghi báo cáo đã duyệt trong tenant X, tạo tệp trong prefix `exports/X/` của tenant X, và không được xóa dữ liệu gốc hay thay chính sách chia sẻ*.

## 2. Quyền đọc: giới hạn cả nội dung và phạm vi quan sát

Quyền **đọc** thường bị xem nhẹ vì không sửa dữ liệu. Nhưng với tài sản cần giữ bí mật, một lần đọc không được phép có thể gây thiệt hại không thể hoàn tác: token đã lộ phải bị thu hồi, dữ liệu cá nhân đã sao chép không thể chắc chắn xóa hết.

Các hành động có thể thuộc phạm vi đọc cần xem xét gồm: `get`, `list`, `search`, `download`, `preview`, truy vấn cơ sở dữ liệu, xuất báo cáo, lấy metadata, truy cập log và bản sao lưu. Không phải hệ thống nào cũng gom tất cả vào cùng một quyền.

**Ví dụ phân tách quyền:** một nhân viên hỗ trợ được xem trạng thái xử lý đơn hàng và tên người nhận đã che một phần, nhưng không được tải toàn bộ số giấy tờ cá nhân hoặc tệp đính kèm riêng tư. Quyền `list` cũng cần đánh giá: danh sách tên file, chủ sở hữu hoặc định danh giao dịch có thể mang thông tin nhạy cảm dù nội dung tệp không đọc được.

Các câu hỏi kiểm tra cho quyền đọc:

- Người được phép xem **đối tượng cụ thể nào**, hay đang được xem toàn bộ tenant/tổ chức?
- API có kiểm tra quyền khi **xem trước, tìm kiếm, tải trực tiếp và xuất dữ liệu**, hay chỉ kiểm tra ở màn hình chính?
- Worker và dashboard nội bộ có dùng cùng ranh giới quyền như API công khai không?
- Quyền đọc có bao gồm **liệt kê metadata** và đọc bản sao lưu, log hoặc dữ liệu xuất ra không?
- Nếu người dùng bị thu hồi quyền, cache hoặc URL ký còn cho phép đọc trong bao lâu?

Thực hành tốt là kiểm tra quyền **ở cấp đối tượng và hành động** mỗi khi có thể, hạn chế trường dữ liệu trả về theo vai trò, đồng thời tách quyền đọc nội dung nhạy cảm khỏi quyền xem các thống kê tổng hợp.

## 3. Quyền ghi: tách tạo mới, sửa, xóa và thay trạng thái

Quyền **ghi** tác động đến **tính toàn vẹn** và đôi khi cả **tính sẵn sàng**. Một tài khoản chỉ cần cập nhật trạng thái công việc không nên được phép sửa người sở hữu tài nguyên, thay số tiền, xóa toàn bộ bảng hay sửa chính sách truy cập.

Trong thiết kế ứng dụng, nên tách các hành động theo ý nghĩa nghiệp vụ:

| Hành động | Ví dụ | Vì sao cần phân tách |
| --- | --- | --- |
| **Create** | Tạo tài liệu của chính mình | Không đồng nghĩa tạo tài liệu cho người khác hoặc tạo trong tenant khác |
| **Update content** | Chỉnh sửa mô tả một yêu cầu | Không đồng nghĩa duyệt yêu cầu hoặc thay chủ sở hữu |
| **Delete** | Xóa bản nháp của mình | Hậu quả khác với chỉnh sửa; có thể cần xác nhận hoặc cơ chế khôi phục |
| **Change state** | Duyệt hóa đơn, đóng phiên xử lý | Có thể có điều kiện nghiệp vụ, giới hạn vai trò và kiểm tra trạng thái trước đó |
| **Grant/share** | Chia sẻ tài liệu với thành viên khác | Là thay đổi quyền truy cập, cần kiểm soát chặt hơn ghi nội dung thông thường |

Không nên suy ra quyền `delete` từ `update` nếu không có yêu cầu nghiệp vụ. Tương tự, quyền ghi một object trong storage không nhất thiết tương đương quyền xóa object hoặc sửa quyền truy cập. Đối với công việc bất đồng bộ, hãy xác định ai đã phê duyệt thao tác và liệu quyền còn hiệu lực khi job thực thi.

**Rủi ro phổ biến:** API nhận `ownerId`, `tenantId` hoặc `isAdmin` từ payload và ghi thẳng vào CSDL. Dù người dùng chỉ được quyền sửa một tài liệu, họ có thể lợi dụng để đổi chủ sở hữu hoặc nâng vai trò. Những thuộc tính phân quyền nhạy cảm phải được xử lý bằng hành động riêng, có kiểm tra quyền phía server.

## 4. Quyền thực thi: phân biệt chạy mã với gọi chức năng nghiệp vụ

**Execute** không phải lúc nào cũng là một cờ chung. Hãy phân biệt:

- **Thực thi chương trình/lệnh:** chạy binary, script, shell, container hoặc một tiến trình. Nguy hiểm khi thành phần xử lý đầu vào không tin cậy có quyền chạy mã tùy ý.
- **Thực thi tác vụ nghiệp vụ:** gọi `approveInvoice`, `startExport`, `rotateKey` hoặc `deployRelease`. Người dùng có thể không có shell nhưng API thực hiện tác vụ đặc quyền thay mặt họ.
- **Thực thi thủ tục CSDL:** gọi stored procedure hoặc function; cần xem thủ tục đó chạy với quyền của người gọi hay chủ sở hữu và thực hiện những thay đổi nào.
- **Thực thi trong CI/CD:** chạy pipeline, workflow, lệnh triển khai hoặc script với token truy cập môi trường. Quyền kích hoạt pipeline có thể dẫn đến sử dụng credential rất mạnh.

Ví dụ: dịch vụ phân tích tệp PDF phải xử lý tệp người dùng tải lên. Cho phép nó chạy công cụ phân tích trong môi trường cô lập, giới hạn CPU/bộ nhớ, hệ thống tệp và mạng có thể là cần thiết. Tuy nhiên, **quyền chạy công cụ xử lý tệp không đồng nghĩa** quyền gọi shell tùy ý, triển khai phiên bản mới, đọc secret của hệ thống hoặc thay đổi IAM.

Một job nền có thể được kích hoạt bởi yêu cầu HTTP hoặc thông điệp queue. Cần ràng buộc job với người yêu cầu, tenant, loại hành động và phạm vi dữ liệu. Quyền **đưa job vào hàng đợi** và quyền **worker thực thi hành động** phải được thiết kế riêng; nếu không, queue có thể trở thành con đường vượt qua phân quyền của API.

### Tránh nhầm lẫn giữa thực thi và quyền sở hữu tiến trình

Một chương trình chỉ cần chạy không có nghĩa nó phải chạy dưới tài khoản `root`, `Administrator` hoặc một service identity có quyền toàn hạ tầng. Quyền trên hệ điều hành, filesystem, secret và mạng phải được hạn chế theo công việc thực tế. Nếu mã xử lý bị khai thác, ranh giới này quyết định mức độ lây lan và thiệt hại.

## 5. Quyền quản trị: quyền thay đổi chính các ranh giới bảo vệ

**Administer** đặc biệt nhạy cảm vì người có quyền quản trị thường có thể **cấp quyền cho người khác, sửa chính sách, thay cấu hình hoặc vô hiệu hóa kiểm soát**. Trong nhiều hệ thống, quyền thay IAM, cấu hình phiên đăng nhập hoặc khóa mã hóa còn có tác động lớn hơn quyền đọc/ghi trực tiếp trên một đối tượng.

Nên tách ít nhất những nhóm sau khi có ý nghĩa nghiệp vụ:

| Nhóm quản trị | Hành động | Giới hạn nên xem xét |
| --- | --- | --- |
| **Quản lý thành viên** | Mời, khóa tài khoản, thay vai trò cơ bản | Chỉ thành viên thuộc đơn vị được quản lý; không tự cấp quyền cao hơn vai trò của mình |
| **Quản lý phân quyền** | Gán vai trò, sửa policy, cấp quyền chia sẻ | Hành động nhạy cảm, audit bắt buộc; có thể cần phê duyệt độc lập |
| **Quản lý hạ tầng** | Đổi mạng, cấu hình storage, scale dịch vụ | Giới hạn theo môi trường/dự án; tách khỏi quyền đọc dữ liệu khách hàng |
| **Quản lý bí mật** | Tạo, thay, thu hồi secret/khóa | Không nhất thiết có quyền đọc nội dung bí mật của mọi ứng dụng |
| **Quản lý dữ liệu** | Sao lưu, phục hồi, xóa dữ liệu diện rộng | Có thể cần cơ chế xác nhận, tách nhiệm vụ và bảo vệ bản sao |
| **Quản lý triển khai** | Phát hành phiên bản, cấu hình pipeline | Tách người duyệt và người thực thi khi rủi ro cao; hạn chế token pipeline |

Đừng xây một vai trò `admin` có mọi quyền chỉ vì dễ triển khai. Có thể cần nhiều vai trò quản trị theo chuyên môn, môi trường và phạm vi tenant. Quyền quản trị tạm thời (*just-in-time privilege*) có thể được cấp theo yêu cầu đã duyệt, có thời hạn và tự thu hồi. Tài khoản khẩn cấp (*break-glass*) cần được kiểm soát độc lập, theo dõi và diễn tập, bởi mục đích khôi phục sự cố không phải giấy phép duy trì quyền cao thường trực.

**Phân tách nhiệm vụ (separation of duties)** giúp tránh một người vừa tạo vừa phê duyệt thay đổi rủi ro cao, chẳng hạn vừa yêu cầu thanh toán vừa duyệt thanh toán, hoặc vừa sửa chính sách IAM vừa duyệt chính sách đó. Đây là kiểm soát bổ sung cho least privilege, phù hợp khi tác động đủ lớn để cần kiểm soát hai người.

## 6. Ma trận quyền theo vai trò, hành động và tài nguyên

Xét hệ thống tài liệu đa tenant gồm chủ sở hữu tài liệu, người xem được mời, dịch vụ xử lý tệp, dịch vụ xuất báo cáo và quản trị viên tổ chức. Một ma trận nên chỉ ra **hành động cụ thể** và **phạm vi thực tế**, thay vì đánh dấu chung chung mỗi vai trò có `read/write/execute/admin`.

| Chủ thể | Đọc | Ghi | Thực thi tác vụ | Quản trị | Phạm vi |
| --- | --- | --- | --- | --- | --- |
| **Chủ sở hữu tài liệu** | Tài liệu của mình | Tạo/sửa nội dung của mình; xóa theo chính sách | Yêu cầu xuất tài liệu mình có quyền | Không mặc nhiên quản trị tenant | Theo tài liệu và tenant |
| **Người xem được mời** | Tài liệu được chia sẻ còn hiệu lực | Không | Không tự tạo job xuất hàng loạt | Không | Tài liệu cụ thể, thời hạn chia sẻ |
| **Worker quét tệp** | Đọc tệp trong vùng chờ quét | Ghi trạng thái/kết quả quét đúng job | Chạy công cụ quét trong môi trường cô lập | Không | Queue/job và vùng object được phân công |
| **Worker xuất báo cáo** | Đọc tập dữ liệu đã được ủy quyền cho job | Ghi bản xuất vào vùng đích | Chạy job xuất đã được phê duyệt | Không | Job, tenant, tập dữ liệu và TTL |
| **Quản trị viên tổ chức** | Metadata cần cho quản lý; nội dung theo chính sách riêng | Quản lý thành viên/chính sách được giao | Kích hoạt chức năng quản lý được cho phép | Quyền quản trị **trong tổ chức** | Không vượt tenant; không mặc nhiên đọc mọi bí mật |
| **Pipeline triển khai** | Đọc gói build và cấu hình cần thiết | Cập nhật tài nguyên triển khai được chỉ định | Triển khai phiên bản được duyệt | Không được tự sửa chính sách mọi môi trường | Theo dự án/môi trường |

Ma trận này là **một ví dụ kiến trúc**, không phải chính sách mặc định của mọi sản phẩm. Quyền cụ thể phụ thuộc chức năng và yêu cầu quản trị của hệ thống.

### Phải đánh giá đường đi đầy đủ

Giả sử người xem được mời có quyền mở một tài liệu qua UI, nhưng có thể gọi endpoint xuất toàn bộ thư mục bằng `folderId`. Nếu API xuất không kiểm tra đúng quyền trên từng đối tượng, quyền đọc giới hạn đã bị vượt qua bởi một đường thực thi tác vụ. Tương tự, một worker có quyền đọc object storage toàn bucket dù chỉ nhận một job có phạm vi nhỏ vẫn tạo khoảng trống lớn khi bị chiếm.

Quyền cần được thể hiện ở **nhiều lớp**: xác thực người gọi, phân quyền nghiệp vụ theo tài nguyên, quyền danh tính máy, quyền mạng/storage/CSDL, và quy tắc khi xử lý job bất đồng bộ. Các lớp này hỗ trợ nhau nhưng không thay thế cho nhau.

## 7. Ranh giới tin cậy và đường leo thang quyền

Sơ đồ mô tả một yêu cầu xuất tài liệu qua API và worker, đồng thời chỉ ra điểm cần kiểm tra quyền.

```mermaid
flowchart LR
    U["Người dùng"] -->|"Yêu cầu xuất tài liệu"| A["API xuất"]
    A -->|"principal/action/resource/tenant"| P["Bộ đánh giá quyền"]
    P -->|"ALLOW hoặc DENY / ERROR"| A
    A -->|"Chỉ sau ALLOW: job có phạm vi"| Q["Queue"]
    Q --> W["Worker xuất"]
    W -->|"Đọc dữ liệu đúng phạm vi"| D[("Kho dữ liệu riêng tư")]
    W -->|"Ghi bản xuất"| O[("Kho bản xuất")]
    A -.-> L["Audit / giám sát"]
    W -.-> L
```

Các ranh giới tin cậy quan trọng là client → API, API → policy, API → queue → worker, worker → dữ liệu và worker → đầu ra. Yêu cầu ban đầu **không phải lệnh thực thi có đặc quyền vô hạn**: worker cần xác minh job hợp lệ, nguồn phát, tenant và phạm vi dữ liệu. Với job bị trì hoãn, phải quyết định rõ có cần đánh giá lại quyền tại thời điểm thực thi hay không.

### Từ thừa quyền đến hậu quả

| Đường tấn công | Quyền bị lợi dụng | Thiệt hại có thể xảy ra | Kiểm soát thiết kế |
| --- | --- | --- | --- |
| Người xem đoán ID tài liệu của tenant khác | Read bị cấp theo vai trò, thiếu kiểm tra đối tượng | Rò rỉ dữ liệu chéo tenant | Phân quyền cấp đối tượng trên mọi đường tải/xem trước/xuất |
| Người sửa nội dung cập nhật trường `role`/`ownerId` | Write vượt khỏi trường dữ liệu được phép | Chiếm quyền tài liệu hoặc tài khoản | Cho phép danh sách trường có thể sửa; hành động thay quyền riêng |
| Người dùng gửi job tùy ý vào queue | Execute qua danh tính worker mạnh | Thực thi tác vụ vượt phạm vi, đọc hoặc xuất dữ liệu | Chặn publisher không hợp lệ, kiểm tra schema/job authorization, giới hạn quyền worker |
| Worker bị chiếm dùng credential xóa toàn bucket | Write/Delete của máy quá rộng | Mất dữ liệu diện rộng | Tách quyền đọc/ghi/xóa, giới hạn prefix/tenant, backup độc lập |
| Người vận hành có quyền sửa policy và đọc mọi secret | Admin quá rộng | Thay chính sách để tự cấp thêm quyền | Tách vai trò, cấp quyền tạm thời, kiểm soát thay đổi, audit |
| Pipeline có quyền deploy và sửa IAM production tùy ý | Execute + Admin kết hợp | Triển khai mã ngoài kiểm soát, nâng quyền môi trường | Tách approval/deploy/IAM; giới hạn môi trường và danh tính pipeline |

Đánh giá rủi ro phải xét **đặc quyền của thành phần nhận yêu cầu**. Một API có thể chỉ cho phép người dùng gọi hành động hẹp nhưng lại sử dụng service account quyền rộng; nếu API cho phép thao tác ngoài dự kiến hoặc bị khai thác, danh tính máy sẽ mở rộng phạm vi ảnh hưởng. Đây là lý do least privilege cần áp dụng cả **người dùng, máy và đường dữ liệu**.

## 8. Minh họa chính sách rõ phạm vi và mặc định từ chối

Một chính sách dễ kiểm chứng cần thể hiện **cho phép có điều kiện**, không chỉ các tên vai trò. Ví dụ dữ liệu mô hình sau là **cú pháp minh họa**, không phải định dạng IAM của nhà cung cấp cụ thể:

```yaml
# Chính sách minh họa, không áp dụng trực tiếp cho sản phẩm cloud.
default_decision: deny
roles:
  document_viewer:
    allows:
      - actions: [document:read, document:preview]
        resource_scope: explicitly_shared_documents
        conditions:
          sharing_must_be_active: true

  document_editor:
    allows:
      - actions: [document:read, document:preview, document:update_content]
        resource_scope: owned_or_assigned_documents
        conditions:
          tenant_match_required: true

service_identities:
  file_scan_worker:
    allows:
      - actions: [object:read]
        resource_scope: pending_scan_prefix
      - actions: [scan_result:write]
        resource_scope: assigned_job_only
    denies:
      - actions: [object:delete, iam:grant, iam:change_policy]
        resource_scope: all
```

Ý nghĩa chính là *không có quy tắc cho phép phù hợp thì từ chối*. Từ chối tường minh có thể giúp bổ sung rào chắn, nhưng không nên giả định mọi hệ thống có cùng thứ tự ưu tiên giữa allow và deny; cần kiểm tra mô hình đánh giá của nền tảng.

Trong ứng dụng, quyết định nên gắn với bốn giá trị `principal`, `action`, `resource`, `context`. Ví dụ mã giả Python cho API đọc tài liệu:

```python
def read_document(identity, document_id, repository, policy):
    if identity is None or not identity.is_verified:
        raise Unauthorized()

    # Metadata được truy xuất từ hệ thống tin cậy; không chấp nhận
    # tenant hoặc chủ sở hữu do client tự khai làm bằng chứng cấp quyền.
    doc = repository.get_metadata(document_id)
    if doc is None:
        raise NotFound()

    try:
        decision = policy.evaluate(
            principal=identity.id,
            action="document:read",
            resource=doc.id,
            context={"tenant_id": doc.tenant_id},
        )
    except PolicyUnavailable:
        raise ServiceUnavailable()  # Không tự cấp quyền khi lỗi.

    if decision != "ALLOW":
        raise Forbidden()  # Bao gồm DENY và kết quả không rõ ràng.

    return repository.read_content(doc.storage_key)
```

Trong ứng dụng thực, phải xử lý lỗi bất thường theo hướng không cho phép, giới hạn quyền service account, che thông tin tồn tại tài liệu theo chính sách phản hồi, chống sai lệch quyền trong khoảng giữa kiểm tra và thao tác, và áp dụng guard cho **mọi** đường đọc. Đừng suy ra có quyền `read` chỉ vì người dùng đăng nhập hoặc client gửi một `documentId` hợp lệ.

### Vì sao không nên dùng quyền tổng quát?

Một quyền dạng `resource:*` hoặc `action:*` có thể cấp nhiều khả năng hơn chức năng thật sự cần. Khi bắt buộc phải dùng quyền rộng ở một lớp hạ tầng, cần giới hạn bằng các điều kiện khác có hiệu lực thật: tài nguyên, tenant, mạng, môi trường, thời gian, bảo vệ credential và theo dõi. Không dùng kiểm soát ở giao diện để bù cho quyền máy được cấp quá rộng.

## 9. Cùng là read/write/execute nhưng mỗi nền tảng có ngữ nghĩa khác

### 9.1. Quyền tệp và thư mục trên hệ điều hành kiểu Unix

Các bit `r`, `w`, `x` của **tệp** thường có nghĩa lần lượt là đọc nội dung, sửa nội dung và thực thi tệp như chương trình. Đối với **thư mục**, ý nghĩa khác: `r` cho phép liệt kê tên mục, `w` cho phép thay đổi mục trong thư mục khi kết hợp các điều kiện phù hợp, `x` cho phép *traverse/search* để đi qua và truy cập mục theo đường dẫn khi các quyền khác cũng cho phép. Quyền trên thư mục mẹ và các cơ chế như ACL có thể ảnh hưởng kết quả.

Ví dụ minh họa các quyền Unix thông thường:

```bash
# Chỉ là ví dụ về cách diễn giải bit quyền trên môi trường Unix.
# File cấu hình: chủ sở hữu đọc/ghi; nhóm chỉ đọc; người khác không có quyền.
chmod 640 app.conf

# Thư mục: chủ sở hữu đọc/ghi/traverse; nhóm đọc/traverse; người khác không có quyền.
chmod 750 reports/
```

`chmod 750 reports/` **không** có nghĩa thành viên nhóm được ghi trong `reports/`; nhóm có quyền đọc/liệt kê và đi qua thư mục theo các quyền được biểu diễn. Một thư mục có `w` nhưng không có `x` cũng không đơn giản đồng nghĩa với khả năng tạo/xóa mọi mục. Khi triển khai cần xét chủ sở hữu, nhóm, ACL, bit đặc biệt, mount và chính sách bảo vệ bổ sung.

Trong môi trường container, quyền file tối thiểu chưa đủ nếu process vẫn chạy với danh tính quá mạnh hoặc có khả năng truy cập host/socket và mạng ngoài phạm vi cần thiết.

### 9.2. Quyền cơ sở dữ liệu

Trong CSDL quan hệ, các quyền thường được chia theo bảng, schema, function hoặc thủ tục. Ví dụ một danh tính dành cho báo cáo có thể chỉ cần `SELECT` trên một tập bảng hoặc view được phép; danh tính ghi nghiệp vụ có thể cần `INSERT`/`UPDATE` trên bảng cụ thể. Quyền xóa (`DELETE`), thay schema (`ALTER`), tạo đối tượng (`CREATE`) hoặc quản lý quyền (`GRANT`) là những hành động cần xem xét riêng theo DBMS.

```sql
-- Minh họa ý tưởng, không phải script có thể áp dụng nguyên trạng cho mọi DBMS.
-- Chỉ cấp quyền đọc đúng view dùng cho báo cáo.
GRANT SELECT ON reporting_view TO reporting_reader;

-- Không tự cấp quyền ghi, xóa bảng hay quản trị schema cho reporting_reader.
```

Nếu API phải đọc và cập nhật dữ liệu bằng cùng một danh tính DB, vẫn nên giới hạn bảng, cột hoặc thủ tục tùy khả năng của nền tảng và thiết kế tách kết nối/danh tính cho các tác vụ nhạy cảm. Cần chú ý **quyền gián tiếp**: một stored procedure được cấp `EXECUTE` có thể thực hiện ghi hoặc đọc dữ liệu bằng quyền của chủ sở hữu tùy cơ chế DBMS. Xét cả nội dung thủ tục, không chỉ tên permission.

### 9.3. Quyền trong cloud IAM và API

Trong hạ tầng cloud, mỗi dịch vụ có các action riêng như đọc object, liệt kê bucket, ghi object, xóa object, tạo instance, giả mạo một danh tính dịch vụ hay thay policy. Khái niệm chung `read/write/admin` chỉ giúp phân loại; **các action gốc và điều kiện tài nguyên** mới quyết định hiệu lực thật.

Một danh tính được đọc object không nhất thiết được liệt kê tên object; một danh tính được tạo máy ảo có thể kết hợp với quyền gán service account mạnh để gián tiếp leo thang quyền. Khi đánh giá quyền, phải xem **chuỗi hành động kết hợp**, kể cả khả năng ủy quyền/giả mạo danh tính, thay chương trình sẽ chạy hoặc sửa policy mà không cần quyền đọc trực tiếp lúc ban đầu.

## 10. Vòng đời quyền: cấp, dùng, xem xét và thu hồi

Least privilege là một quy trình liên tục. Quyền phù hợp hôm nay có thể thừa khi người dùng đổi vai trò, chuyển tổ chức hoặc một dịch vụ ngừng sử dụng chức năng cũ.

| Thời điểm | Câu hỏi | Kiểm soát nên có |
| --- | --- | --- |
| **Tạo tài khoản/tài nguyên** | Quyền mặc định nào là đủ? | Vai trò ít quyền, tài nguyên riêng tư, mặc định từ chối |
| **Yêu cầu quyền mới** | Nhiệm vụ gì, tài nguyên nào, trong bao lâu? | Có lý do, owner chịu trách nhiệm, phạm vi và thời hạn rõ ràng |
| **Cấp quyền** | Ai phê duyệt và ai thực hiện? | Tách nhiệm vụ khi cần, audit, cấp đúng phạm vi |
| **Sử dụng quyền** | Quyền có đang được dùng đúng mục đích? | Quan sát hành động quan trọng; cảnh báo lạm dụng |
| **Đổi nhiệm vụ/nghỉ việc** | Quyền cũ có còn cần thiết không? | Thu hồi kịp thời, cập nhật vai trò, credential và phiên |
| **Rà soát định kỳ** | Quyền nào đã thừa hoặc quá rộng? | Re-certification, kiểm tra quyền thực dùng và ngoại lệ |
| **Sự cố và khôi phục** | Cần quyền khẩn cấp ra sao, khi nào thu hồi? | Break-glass được ghi nhận, giới hạn thời gian và rà soát hậu kiểm |

Không nên dùng một tài khoản dùng chung cho nhiều người nếu điều đó làm mất khả năng quy trách nhiệm và thu hồi quyền. Với dịch vụ máy, ưu tiên danh tính riêng theo workload và credential ngắn hạn khi nền tảng hỗ trợ; tránh lưu khóa cố định trong mã hoặc dùng một secret cho nhiều môi trường.

### Quyền tạm thời và quyền thường trực

Thao tác xóa dữ liệu diện rộng có thể cần quyền quản trị trong thời gian bảo trì nhưng không cần cấp thường trực. Có thể triển khai quy trình yêu cầu – phê duyệt – cấp trong thời gian giới hạn – tự thu hồi – ghi audit. Chính sách phải bảo vệ cả trường hợp **cấp quyền thất bại một phần** hoặc **thu hồi không thành công**, bởi quyền tồn dư là nguồn rủi ro thực tế.

## 11. Kiểm tra least privilege bằng threat modeling và kiểm thử âm

Khi review một thay đổi kiến trúc, hãy lần theo **tài sản và đường quyền** rồi đặt câu hỏi nếu một danh tính bị chiếm, nó có thể **đọc gì, sửa gì, chạy gì và quản trị gì**. Cần xem cả các quyền kết hợp dẫn đến leo thang gián tiếp.

### Quy trình review ngắn

1. **Liệt kê chủ thể:** người dùng, vai trò, dịch vụ, worker, job, pipeline, tài khoản khẩn cấp.
2. **Định nghĩa nhiệm vụ:** thao tác được ủy quyền cụ thể; không bắt đầu bằng việc chọn role có sẵn rộng nhất.
3. **Liệt kê tài nguyên và ranh giới:** tenant, đối tượng dữ liệu, bảng, thư mục, bucket/prefix, queue, secret và môi trường.
4. **Ánh xạ quyền:** tách read, create/update/delete, execute nghiệp vụ/chương trình, thay policy và quản trị; ghi cả điều kiện thời gian.
5. **Thử kịch bản vượt quyền:** người dùng khác tenant, worker bị chiếm, job giả, token cũ, route mới thiếu guard, quyền bị thu hồi, dịch vụ phân quyền timeout.
6. **Giảm phạm vi:** loại hành động thừa, tách danh tính, tách nhiệm vụ phê duyệt, giới hạn tài nguyên và thời gian, cô lập thành phần.
7. **Xác minh bằng hành vi:** kiểm thử âm ở API và IAM thực; đo side effect, audit, khả năng thu hồi; ghi owner và rủi ro còn lại.

### Ma trận kiểm thử thực tế

| Chủ thể và hành động thử | Kết quả mong đợi | Lớp kiểm soát được kiểm chứng |
| --- | --- | --- |
| Người xem mở tệp đã chia sẻ hợp lệ | Đọc được đúng tệp trong thời hạn quyền | Phân quyền theo đối tượng và điều kiện |
| Người xem sửa/xóa tài liệu vừa được chia sẻ | Bị từ chối; không thay đổi bản ghi/tệp | Write/Delete tách khỏi Read |
| Người A đọc ID tài liệu của tenant B | Bị từ chối ở mọi đường đọc/xuất/xem trước | Ranh giới tenant và object-level authorization |
| Editor gửi payload đổi `ownerId` hoặc `role` | Không đổi quyền/chủ sở hữu trái phép | Field-level authorization và hành động quản trị riêng |
| Worker quét đọc object ngoài job được giao | Bị chặn bởi policy ứng dụng và/hoặc IAM theo thiết kế | Quyền danh tính máy trên dữ liệu |
| Worker thử xóa dữ liệu gốc hoặc sửa IAM | Bị từ chối ở tầng storage/IAM | Tách quyền Read/Write/Admin |
| Thành viên thường gọi endpoint thay role | Bị từ chối; không có side effect | Quyền quản trị và default deny |
| Policy service timeout trước khi cấp quyền | Không thực hiện hành động nhạy cảm | Fail secure tại ranh giới phân quyền |
| Pipeline triển khai staging muốn sửa IAM production | Bị từ chối ngay tại nền tảng | Phạm vi môi trường và danh tính pipeline |
| Quyền tạm thời hết hạn hoặc bị thu hồi | Không còn thực hiện được hành động ngoài cửa sổ cho phép | Thu hồi và hiệu lực quyền |

**Đọc lại trạng thái sau khi thử** quan trọng hơn chỉ quan sát mã HTTP. Một API có thể trả `403` nhưng đã enqueue job, tạo URL ký hoặc thay bản ghi trước khi từ chối. Kiểm tra CSDL, queue, storage và audit để xác nhận không có hành động trái quyền.

Đối với bảo mật theo đối tượng, người dùng phải bị chặn **ngay cả khi đoán đúng ID**. ID ngẫu nhiên, API chỉ hiển thị nút cho người có quyền và giao diện ẩn chức năng không thay thế kiểm tra quyền ở máy chủ.

## 12. Bài thực hành: thiết kế quyền cho hệ thống xử lý hóa đơn

**Bối cảnh:** Ứng dụng đa tenant cho nhân viên tải hóa đơn lên, kế toán kiểm tra, kế toán trưởng duyệt thanh toán, worker tạo tệp báo cáo và đội vận hành quản lý môi trường. Hiện mọi thành phần đang dùng một service account có quyền đọc, ghi, xóa mọi hóa đơn và thay đổi chính sách truy cập.

**Nhiệm vụ:**

1. Lập ma trận ít nhất bốn vai trò: nhân viên nhập hóa đơn, kế toán, kế toán trưởng, worker báo cáo. Phân biệt `invoice:read`, `invoice:create`, `invoice:update`, `invoice:approve`, `report:execute` và `iam:manage`.
2. Xác định ai được xem/sửa dữ liệu **cùng tenant**, ai được duyệt, ai chỉ được chạy job và ai hoàn toàn không cần quyền quản trị IAM.
3. Chỉ ra tối thiểu ba kịch bản khi service account dùng chung bị chiếm hoặc người dùng cố vượt quyền qua API.
4. Đề xuất các danh tính máy tách biệt, phạm vi dữ liệu, giới hạn thời gian và cơ chế audit cho hành động duyệt hóa đơn.
5. Viết ít nhất bốn kiểm thử âm, trong đó phải có kiểm thử người nhập hóa đơn không tự duyệt, worker không thể sửa IAM và người tenant A không đọc được hóa đơn tenant B.

**Gợi ý đáp án:** Nhân viên nhập có thể tạo và đọc hóa đơn của mình; kế toán xem và cập nhật trường nghiệp vụ của hóa đơn được giao; kế toán trưởng duyệt hóa đơn hợp lệ trong phạm vi tenant; worker báo cáo đọc tập dữ liệu được phép và tạo báo cáo cho job đã được phê duyệt. Không vai trò nào trong bốn vai trò này cần quyền quản trị IAM hạ tầng theo chức năng mô tả. Nên tách service identity của API, worker báo cáo và quản trị hạ tầng; giới hạn tài nguyên theo tenant/job, tách quyền xóa khỏi quyền ghi thông thường và ghi audit hành động duyệt. Với quyền duyệt nhạy cảm, xem xét tách người tạo và người duyệt cùng các điều kiện trạng thái hóa đơn.

Ví dụ kiểm thử âm: (1) người tạo hóa đơn không thể tự gọi endpoint duyệt khi chưa có role phù hợp; (2) worker báo cáo không thể xóa hóa đơn gốc hoặc sửa policy; (3) người tenant A không đọc hoặc xuất dữ liệu của tenant B; (4) kế toán trưởng không thể duyệt hóa đơn của tenant khác; (5) khi dịch vụ quyền timeout, hóa đơn không bị chuyển trạng thái `approved`. Cần xác nhận **không có thay đổi trạng thái hoặc sự kiện thanh toán trái quyền**.

## 13. Checklist least privilege trước triển khai

- [ ] Mỗi danh tính người dùng và máy có nhiệm vụ, tài nguyên và thời gian hiệu lực được mô tả rõ.
- [ ] Hành động đọc, tạo, cập nhật, xóa, thực thi và quản trị được phân tách phù hợp ngữ nghĩa nền tảng.
- [ ] Quyền đọc được giới hạn theo đối tượng/tenant và được kiểm tra ở mọi đường tìm kiếm, xem trước, tải, xuất dữ liệu.
- [ ] Quyền ghi không ngầm cho phép thay trường sở hữu, role, chính sách hoặc xóa dữ liệu ngoài nhiệm vụ.
- [ ] Quyền chạy job, stored procedure, pipeline hoặc chương trình không tự kéo theo quyền hệ thống/credential cao hơn yêu cầu.
- [ ] Vai trò quản trị được phân chia theo chức năng, phạm vi và môi trường; thao tác nhạy cảm có audit và phê duyệt khi cần.
- [ ] Tách danh tính dịch vụ và hạn chế IAM/storage/DB/network để giảm phạm vi ảnh hưởng nếu một thành phần bị chiếm.
- [ ] Không dùng trạng thái thiếu policy hoặc timeout để cấp quyền mặc định; kiểm soát quan trọng xử lý lỗi theo fail secure.
- [ ] Có cơ chế cấp quyền có thời hạn, thu hồi và rà soát quyền tồn dư; tài khoản khẩn cấp được quản lý riêng.
- [ ] Đã thử cả đường API công khai, nội bộ, queue/worker và pipeline; kiểm tra kết quả thực tế sau khi thử vượt quyền.
- [ ] Quyền mở rộng hoặc ngoại lệ có lý do nghiệp vụ, người chịu trách nhiệm, bằng chứng kiểm chứng và thời hạn đánh giá lại.

## Kết luận

**Quyền đọc, ghi, thực thi và quản trị** là các nhóm khả năng có tác động khác nhau đến bí mật, toàn vẹn và khả năng phục vụ. Vận dụng **least privilege** không dừng ở việc gán một vai trò có tên nghe hạn chế: cần quy định chính xác **chủ thể nào làm hành động nào trên tài nguyên nào, trong điều kiện nào**, rồi kiểm chứng cả những điều người đó **không được làm**. Tách quyền theo chức năng, tenant, môi trường và thời gian; hạn chế danh tính dịch vụ; kiểm soát các đường job bất đồng bộ; mặc định từ chối và xử lý lỗi an toàn giúp giảm bề mặt tấn công và giữ phạm vi ảnh hưởng ở mức có thể kiểm soát khi một lớp bảo vệ thất bại.
