# Gán nhân sự vào đơn vị, chức trách và phạm vi phục vụ

> **Trọng tâm bài học:** Mô hình hóa phân công nhân sự theo đơn vị, chức trách, phạm vi phục vụ và thời gian để định tuyến công việc đúng người trong cơ sở y tế. **Nguyên tắc cốt lõi:** Một phân công hợp lệ không tự bảo đảm còn chỗ đặt lịch hoặc có quyền trên mọi hồ sơ; mỗi thao tác phải khớp hành động, bản ghi và hiệu lực, đồng thời giữ nguyên lịch sử khi điều chuyển.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô hình hóa một người có nhiều phân công đồng thời hoặc kế tiếp mà không nhân bản hồ sơ nhân sự.
- Phân biệt nơi trực thuộc, nơi phục vụ, chức trách nghiệp vụ, quyền thao tác và năng lực được cấu hình cho đặt lịch.
- Mô tả được ai được xem, tạo, sửa, phê duyệt hoặc thu hồi một bản ghi trong từng đơn vị, tại một thời điểm cụ thể.
- Xử lý ảnh hưởng của điều chuyển, thay ca, nghỉ việc và ủy nhiệm tạm thời tới công việc đang mở.
- Kiểm chứng đặt trùng lịch, gộp hồ sơ người bệnh trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả có lưu vết bằng dữ liệu giả lập.

Một nhân sự có thể làm tại nhiều cơ sở, tham gia nhiều đơn vị và giữ những chức trách khác nhau theo từng thời kỳ. Nếu hệ thống chỉ lưu một trường “khoa/phòng hiện tại” trên hồ sơ nhân sự, việc điều chuyển dễ làm mất lịch sử, mở quyền quá rộng hoặc khiến lịch hẹn vẫn được đặt cho người đã hết thời gian phục vụ.

Bài này tập trung vào cách phân tích quan hệ **nhân sự – đơn vị – chức trách – phạm vi phục vụ** trong vận hành cơ sở y tế. Quan hệ này phải hỗ trợ được đặt lịch, tiếp nhận, quản lý lượt khám, xử lý chỉ định dịch vụ, trả kết quả, cấp phát thuốc, viện phí và đối chiếu quyền lợi bảo hiểm mà không đánh đồng các đối tượng đó.

Các đơn vị, nhân vật, mã hồ sơ, thời điểm và số tiền bên dưới đều là dữ liệu giả lập. Quy tắc phê duyệt trong ví dụ là lựa chọn thiết kế của cơ sở giả lập, không phải tiêu chuẩn áp dụng chung. Bài học không xác định điều kiện hành nghề, thẩm quyền chuyên môn, tiêu chuẩn chẩn đoán hay phương án điều trị. Những điều kiện đó phải do đầu mối có trách nhiệm của cơ sở xác nhận; BA chuyển điều kiện đã được xác nhận thành dữ liệu, quy tắc và bằng chứng kiểm thử.

## 1. Bắt đầu từ các câu hỏi vận hành

Khi người dùng nói “chị Lan thuộc bộ phận tiếp nhận”, BA chưa có đủ dữ kiện để thiết kế quyền hoặc đặt lịch. Cần tách ít nhất các câu hỏi sau:

| Câu hỏi | Ý nghĩa cần làm rõ |
|---|---|
| Chị Lan là ai? | Một hồ sơ nhân sự ổn định, có mã riêng và liên kết tài khoản phù hợp |
| Trực thuộc đơn vị nào? | Đơn vị quản lý nhân sự hoặc nơi chịu trách nhiệm hành chính |
| Đang phục vụ ở đâu? | Cơ sở, đơn vị, quầy hoặc địa điểm làm việc cụ thể |
| Làm việc gì? | Chức trách như tiếp nhận, xử lý dịch vụ, thu ngân hoặc đối soát |
| Được thao tác gì? | Các hành động cụ thể trên đúng loại bản ghi |
| Được phục vụ trong khoảng nào? | Khoảng hiệu lực phân công và lịch làm việc thực tế |
| Được tiếp cận những trường hợp nào? | Các lượt khám, chỉ định hoặc nhiệm vụ có liên hệ hợp lệ với phạm vi phân công |
| Ai cho phép và ai chịu trách nhiệm? | Người đề xuất, người phê duyệt, lý do và bằng chứng thay đổi |

Ví dụ, thuộc bộ phận tiếp nhận không tự động cho phép sửa kết quả dịch vụ. Có mặt tại cơ sở CS01 cũng không tự động cho phép xem mọi hồ sơ người bệnh từng đến CS01. Phân công tổ chức, quyền thao tác và quan hệ với công việc phải được mô tả riêng.

## 2. Tách các khái niệm dễ bị gộp nhầm

### 2.1. Nhân sự khác tài khoản đăng nhập

**Hồ sơ nhân sự** đại diện cho người tham gia vận hành. **Tài khoản** là phương tiện truy cập hệ thống. BA cần thống nhất cách liên kết hai đối tượng, xử lý trường hợp chưa được cấp tài khoản, khóa tài khoản hoặc đổi thông tin đăng nhập.

Không dùng tên hiển thị làm khóa nhân sự. Hai người cùng tên phải có hai mã khác nhau. Một người được phân công thêm đơn vị không phải là lý do để tạo hồ sơ nhân sự thứ hai.

Ví dụ, `NS-001` là mã nhân sự của Lan. Việc Lan chuyển từ quầy Q1 sang Q2 không làm thay đổi mã này. Các phân công cũ vẫn tham chiếu `NS-001`; tài khoản bị khóa không được làm biến mất tên người đã thực hiện giao dịch trước đó.

### 2.2. Đơn vị quản lý khác đơn vị phục vụ

Một người có thể trực thuộc đơn vị quản lý nhân sự A nhưng được phân công phục vụ tại đơn vị B trong một khoảng thời gian. Nếu hai ý nghĩa dùng chung một trường, báo cáo nhân sự và kiểm tra quyền thường mâu thuẫn.

Nên xác định rõ:

- Đơn vị trực thuộc dùng cho mục đích nào: quản lý nhân sự, báo cáo biên chế hoặc đầu mối quản lý.
- Đơn vị phục vụ dùng cho mục đích nào: nhận việc, đặt lịch, xử lý chỉ định hoặc kiểm tra phạm vi bản ghi.
- Một phân công có thể bao gồm nhiều cơ sở hay phải tạo riêng theo từng cơ sở.
- Thay đổi cấu trúc đơn vị có làm đổi mã hay chỉ đổi tên; bản ghi quá khứ sẽ hiển thị thế nào.

Không mặc định quyền ở đơn vị cha bao trùm toàn bộ đơn vị con. Cơ sở phải xác nhận cơ chế kế thừa cho từng nhóm thao tác. Quyền xem báo cáo tổng hợp có thể khác quyền mở từng kết quả dịch vụ.

### 2.3. Chức trách khác quyền thao tác

**Chức trách** diễn tả trách nhiệm trong quy trình, ví dụ “thu ngân tại CS01”. **Quyền thao tác** diễn tả một hành động trên một loại đối tượng, ví dụ “ghi nhận khoản thu”, “lập đề nghị hoàn tiền”, “phê duyệt hoàn tiền”.

Một chức trách có thể được gắn với một bộ quyền đã được duyệt, nhưng không nên dùng nhãn chức trách thay cho mô tả từng quyền. Cùng tên “quản lý” ở hai đơn vị không bảo đảm có cùng phạm vi dữ liệu hoặc cùng hạn mức phê duyệt.

Các quyền có rủi ro cao cần tách riêng, chẳng hạn:

- Sửa thông tin định danh và phê duyệt gộp hồ sơ người bệnh.
- Nhập bản nháp kết quả, phát hành kết quả và lập bản điều chỉnh.
- Lập yêu cầu hủy dịch vụ, phê duyệt hủy và thực hiện hoàn tiền.
- Tạo hoặc sửa phân công nhân sự và phê duyệt phân công đó.
- Xem báo cáo viện phí và xuất dữ liệu chi tiết ra ngoài hệ thống.

### 2.4. Phạm vi phục vụ khác điều kiện chuyên môn

Phạm vi phục vụ trong mô hình nghiệp vụ có thể gồm cơ sở, đơn vị, điểm phục vụ, nhóm dịch vụ, loại nhiệm vụ và khoảng thời gian. Đây là các giới hạn mà hệ thống dùng để định tuyến công việc hoặc kiểm tra quyền.

Việc đánh dấu “được nhận việc cho nhóm dịch vụ X” chỉ được thực hiện sau khi đầu mối có thẩm quyền của cơ sở đã xác nhận các điều kiện liên quan. Không suy ra đủ điều kiện chuyên môn từ một chức danh, tài khoản đang hoạt động hoặc thao tác gán quyền. Tài liệu yêu cầu phải ghi rõ nguồn xác nhận và quy trình duy trì thông tin đó, nhưng không tự đặt ra tiêu chuẩn hành nghề.

### 2.5. Phân công khác ca làm và lịch hẹn

| Đối tượng | Trả lời câu hỏi | Ví dụ giả lập |
|---|---|---|
| Phân công | Người này được phục vụ ở đâu, với chức trách gì, từ khi nào? | Bình được nhận việc tại DV-CS01 trong tháng 8 |
| Ca làm/lịch sẵn sàng | Trong khoảng nào của ngày người này có thể được bố trí? | Bình sẵn sàng 08:00–12:00 ngày 14/08 |
| Lịch hẹn | Năng lực nào đã được giữ chỗ cho một yêu cầu cụ thể? | Giữ Bình trong khoảng 09:00–09:30 |
| Lượt khám | Lần tiếp nhận thực tế của người bệnh được quản lý thế nào? | `LK-501` phát sinh khi người bệnh tới cơ sở |

Phân công có hiệu lực cả tháng không có nghĩa là người đó rảnh tất cả các ngày trong tháng. Ngược lại, một ô lịch trống không đủ điều kiện để nhận lịch hẹn nếu phân công đã hết hiệu lực.

## 3. Mô hình quan hệ đề xuất

Một mô hình tối thiểu có thể biểu diễn như sau:

```mermaid
erDiagram
    NHAN_SU ||--o{ PHAN_CONG : duoc_gan
    DON_VI ||--o{ PHAN_CONG : tiep_nhan
    CHUC_TRACH ||--o{ PHAN_CONG : quy_dinh_vai_tro
    PHAN_CONG ||--o{ PHAM_VI_PHUC_VU : gioi_han
    CHUC_TRACH ||--o{ QUYEN_CHUC_TRACH : gom
    PHAN_CONG ||--o{ CA_LAM : duoc_bo_tri
    PHAN_CONG ||--o{ BAN_GIAO_CONG_VIEC : phat_sinh
    NHAN_SU ||--o{ LIEN_KET_TAI_KHOAN : truy_cap
```

Sơ đồ là mô hình khái niệm, không bắt buộc mỗi khái niệm phải thành một bảng vật lý. Cần giữ được các ý nghĩa sau khi chuyển sang thiết kế chi tiết:

1. Một phân công có định danh riêng và có hiệu lực theo thời gian.
2. Quyền đến từ chức trách phải bị giới hạn bởi phạm vi phân công, không phải cứ có quyền là dùng trên mọi bản ghi.
3. Lịch làm việc và giữ chỗ là dữ liệu riêng, không được suy ra hoàn toàn từ phân công.
4. Bản ghi nghiệp vụ lưu được người thực hiện và ngữ cảnh phân công lúc thao tác.
5. Thay đổi hôm nay không được ghi đè bối cảnh của giao dịch đã hoàn thành hôm qua.

### Bộ dữ liệu của một phân công

| Trường | Ý nghĩa và điểm cần chốt |
|---|---|
| `assignment_id` | Mã phân công duy nhất, không tái sử dụng cho người khác |
| `staff_id` | Tham chiếu một hồ sơ nhân sự |
| `unit_id`, `site_id` | Đơn vị phục vụ và cơ sở áp dụng; tránh chỉ lưu tên tự do |
| `role_id` | Chức trách trong chính phân công này |
| `scope` | Nhóm dịch vụ, điểm phục vụ, loại công việc hoặc giới hạn dữ liệu đã được duyệt |
| `valid_from`, `valid_to` | Khoảng hiệu lực nghiệp vụ, có múi giờ và quy ước biên rõ ràng |
| `approval_state` | Trạng thái đề xuất/phê duyệt của phân công |
| `suspension_periods` | Các khoảng tạm dừng, nếu cơ sở sử dụng |
| `is_primary` | Dấu hiệu phân công chính nếu cần báo cáo; không tự làm tăng quyền |
| `approved_by`, `approved_at` | Ai duyệt và thời điểm duyệt |
| `reason`, `source_reference` | Lý do thay đổi và tham chiếu căn cứ nội bộ |
| `created_at`, `recorded_by`, `version` | Thời điểm ghi nhận, người nhập và phiên bản phục vụ truy vết |

Không bắt buộc tổng “tỷ lệ phân bổ” giữa các phân công bằng 100% nếu cơ sở chưa dùng cơ chế phân bổ năng lực đó. Nếu có tỷ lệ, phải chốt nó dùng để tính chi phí, thời gian hay khả năng nhận lịch. Một tỷ lệ phục vụ báo cáo không tự trở thành công thức chia suất đặt lịch.

## 4. Hiệu lực, phê duyệt và lịch sử thay đổi

### 4.1. Phê duyệt khác đang có hiệu lực

Phân công có thể đi qua các trạng thái:

```mermaid
flowchart LR
    N["Nháp"] --> C["Chờ phê duyệt"]
    C --> D["Đã duyệt"]
    C --> T["Từ chối"]
    N --> H["Hủy đề xuất"]
    C --> H
```

Với bản đã duyệt, hệ thống tính tình trạng sử dụng theo thời điểm kiểm tra: chưa tới hiệu lực, đang hiệu lực, tạm dừng hoặc đã hết hiệu lực. Không nên đồng nhất “đã duyệt” với “được dùng ngay”.

Ví dụ, phân công được duyệt ngày 10/08 nhưng `valid_from` là 15/08 không cấp quyền cho ngày 14/08. Phân công đã duyệt vẫn không nhận việc trong khoảng tạm dừng được cấu hình.

### 4.2. Quy ước thời gian phải thống nhất

Ví dụ trong bài dùng múi giờ `UTC+07:00` và khoảng nửa mở `[bắt đầu, kết thúc)`: có hiệu lực tại thời điểm bắt đầu, hết hiệu lực đúng thời điểm kết thúc.

- Phân công cũ kết thúc 12:00 và phân công mới bắt đầu 12:00 không tạo khoảng chồng chỉ vì cùng mốc 12:00.
- Nếu nhận một nhiệm vụ từ 11:50 đến 12:20, cần kiểm tra toàn bộ khoảng công việc, không chỉ thời điểm bắt đầu.
- Nếu nhiệm vụ không có thời lượng xác định, phải mô tả quy tắc bàn giao khi phân công kết thúc.
- Trường `valid_to` rỗng chỉ có nghĩa chưa xác định ngày kết thúc; lịch làm, tài khoản hoặc các điều kiện khác vẫn có thể chặn thao tác.

Phải phân biệt **thời điểm có hiệu lực** với **thời điểm nhập thay đổi vào hệ thống**. Nếu cán bộ ghi nhận muộn một quyết định điều chuyển, hệ thống cần giữ cả hai mốc. Không dùng việc nhập ngày hiệu lực lùi về trước để âm thầm hợp thức hóa giao dịch vốn không được phép tại thời điểm xảy ra.

### 4.3. Không xóa dấu vết khi điều chuyển

Khi Bình đổi đơn vị từ 15/08, cách xử lý an toàn cho lịch sử là đóng khoảng hiệu lực cũ và tạo phân công mới hoặc phiên bản mới có liên kết rõ ràng. Không thay `unit_id` của bản cũ rồi để mọi dịch vụ đã thực hiện trước 15/08 hiển thị như do đơn vị mới xử lý.

Một sự kiện thay đổi cần lưu được:

- Đối tượng và phiên bản bị thay đổi.
- Giá trị trước, giá trị sau và thời điểm hiệu lực.
- Người đề nghị, người phê duyệt, người ghi nhận và lý do.
- Các lịch hẹn, công việc hoặc quyền truy cập bị ảnh hưởng.
- Kết quả xử lý ảnh hưởng: đã bàn giao, cần đổi lịch, bị chặn hay đang chờ giải quyết.

Nhật ký cũng cần giới hạn người xem và chống sửa bằng chức năng nghiệp vụ thông thường. Không chép toàn bộ nội dung nhạy cảm của hồ sơ vào mọi thông báo thay đổi nhân sự.

## 5. Xác định quyền theo cả hành động và bản ghi

Một quyết định cho phép thao tác nên trả lời đồng thời:

```text
Tài khoản đang hợp lệ?
→ Người dùng được liên kết với nhân sự nào?
→ Có phân công đã duyệt, đang có hiệu lực cho ngữ cảnh này?
→ Chức trách có quyền cho hành động đang yêu cầu?
→ Bản ghi thuộc phạm vi đơn vị/công việc được phép?
→ Trạng thái bản ghi có cho phép hành động đó?
→ Có giới hạn bổ sung hoặc điều kiện phân tách trách nhiệm?
→ Cho phép hoặc từ chối, kèm lý do truy vết phù hợp.
```

Đây là chuỗi điều kiện cùng phải đạt, không phải danh sách lựa chọn chỉ cần đạt một điều kiện. Không tìm thấy điều kiện cấp quyền thì từ chối theo chính sách đã được cơ sở phê duyệt. Nếu một người có nhiều phân công, việc đánh giá phải bảo đảm quyền và phạm vi khớp trong một ngữ cảnh hợp lệ, tránh ghép quyền ở CS01 với phạm vi CS02 để tạo quyền chưa từng được cấp.

Việc ẩn nút trên giao diện chỉ hỗ trợ trải nghiệm. Mọi đường thao tác như màn hình, API, nhập tệp, tác vụ nền và tải xuống phải áp dụng cùng quy tắc quyền phía xử lý.

### Ma trận mẫu của cơ sở giả lập

| Chức trách | Được làm trong phạm vi phân công | Không được suy rộng thành |
|---|---|---|
| Tiếp nhận | Tra cứu định danh tối thiểu, lập lịch hẹn, mở lượt khám theo quy trình | Xem toàn bộ kết quả; tự phê duyệt gộp hồ sơ |
| Điều phối | Phân lịch và bàn giao công việc được giao quản lý | Tự cấp mọi quyền cho nhân sự; thay người đã ký trên bản ghi cũ |
| Nhân sự xử lý dịch vụ | Nhận nhiệm vụ, cập nhật tiến độ và dữ liệu bản nháp được cho phép | Phát hành mọi kết quả hoặc sửa bản đã phát hành |
| Người kiểm soát phát hành kết quả | Phê duyệt/phát hành theo luồng được cơ sở xác nhận | Xóa bản gốc hoặc thay dấu vết người thực hiện |
| Thu ngân | Ghi nhận khoản thu, lập đề nghị hoàn tiền theo phạm vi | Tự phê duyệt đề nghị hoàn tiền do mình lập |
| Đối soát bảo hiểm | Xem thông tin cần thiết cho hồ sơ đối soát được giao | Mặc nhiên xem toàn bộ hồ sơ chuyên môn của người bệnh |
| Quản trị phân công | Chuẩn bị và cập nhật phân công theo quy trình duyệt | Tự sử dụng các quyền nghiệp vụ vừa gán cho người khác |

Các quyền gộp hồ sơ, phê duyệt hoàn tiền và điều chỉnh kết quả cần được gán tường minh. Không coi đó là hệ quả mặc định của việc “quản lý đơn vị”. Việc hạn chế người tự duyệt giao dịch do mình lập là quy tắc của ví dụ; nếu cơ sở có quy trình khác, BA phải mô tả điều kiện, phê duyệt và kiểm soát thay thế cụ thể.

Nếu cơ sở có cơ chế truy cập ngoại lệ, cần mô tả riêng người đủ điều kiện sử dụng, lý do bắt buộc, phạm vi, thời hạn và việc rà soát sau sử dụng. Không giải quyết ngoại lệ bằng cách cấp vĩnh viễn quyền xem toàn bộ dữ liệu.

## 6. Liên hệ phân công với chuỗi bản ghi người bệnh

Các đối tượng sau có quan hệ nhưng không thay thế cho nhau:

| Đối tượng | Nội dung chính | Phân công nhân sự ảnh hưởng thế nào? |
|---|---|---|
| Hồ sơ người bệnh | Định danh và liên kết tới lịch sử theo mô hình của cơ sở | Quyền tra cứu, cập nhật định danh, đề nghị và duyệt gộp |
| Lịch hẹn | Giữ chỗ dự kiến theo thời gian, nguồn lực và dịch vụ | Kiểm tra năng lực, ca làm, phân công và xung đột |
| Lượt khám | Một lần tiếp nhận/quản lý hoạt động thực tế | Đơn vị phụ trách, người tiếp nhận, bàn giao trách nhiệm |
| Chỉ định dịch vụ | Yêu cầu dịch vụ gắn với ngữ cảnh nghiệp vụ hợp lệ | Đơn vị nhận, người nhận xử lý, quyền cập nhật và hủy |
| Kết quả | Dữ liệu đầu ra của dịch vụ, có trạng thái và phiên bản | Người nhập, người kiểm soát phát hành, người điều chỉnh |
| Giao dịch viện phí | Nghĩa vụ thanh toán và các khoản thu, hoàn, điều chỉnh | Người lập, thu, duyệt; phạm vi đơn vị và phân tách trách nhiệm |
| Hồ sơ đối soát bảo hiểm | Các dòng yêu cầu/quyết toán theo quy tắc đã xác nhận | Người xử lý được thấy đúng phần thông tin và phần tiền cần đối soát |

Một người bệnh có thể có nhiều lịch hẹn và nhiều lượt khám. Một lượt khám có thể có nhiều chỉ định. Kết quả phải gắn đúng chỉ định và phiên bản; không chỉ gắn tên nhân sự hay tên người bệnh để tìm lại. Hủy lịch hẹn chưa chắc hủy được lượt khám đã mở; kết thúc phân công cũng không được xóa các chỉ định hoặc kết quả do người đó từng xử lý.

### Ba góc nhìn đơn vị trên một dịch vụ

Đối với một chỉ định, có thể cần phân biệt:

1. **Đơn vị yêu cầu**: nơi phát sinh yêu cầu.
2. **Đơn vị thực hiện**: nơi nhận và hoàn thành công việc.
3. **Đơn vị ghi nhận doanh thu/thu tiền**: phục vụ quản lý viện phí theo cấu hình của cơ sở.

Không mặc định ba đơn vị giống nhau. Cũng không lấy đơn vị hiện tại của nhân sự để tự cập nhật ba giá trị này. Khi phân tích báo cáo, cần chỉ rõ đang nhóm theo đơn vị nào và lấy đơn vị tại thời điểm nào.

Tương tự, đơn vị phụ trách thu tiền không quyết định người bệnh hay bên bảo hiểm phải chịu bao nhiêu. Phân bổ nghĩa vụ thanh toán là dữ liệu riêng, dựa trên căn cứ đã được xác nhận và trạng thái xét duyệt/quyết toán, không dựa trên chức trách của người nhập liệu.

## 7. Điều chuyển, thay ca và ủy nhiệm không chỉ là sửa danh mục

Trước khi kết thúc một phân công, cần kiểm kê các đối tượng còn mở trong phạm vi đó:

| Đối tượng còn mở | Câu hỏi cần giải quyết |
|---|---|
| Lịch hẹn tương lai | Có đổi người phục vụ, đổi giờ hay giữ lại theo phân công khác hợp lệ? |
| Lượt khám đang xử lý | Ai nhận trách nhiệm tiếp theo? Những tác vụ nào cần bàn giao? |
| Chỉ định chưa hoàn tất | Đơn vị vẫn nhận việc hay phải chuyển? Người nào đủ quyền tiếp nhận? |
| Kết quả đang ở bản nháp/chờ phát hành | Ai được tiếp tục và ai được kiểm soát phát hành? |
| Đề nghị hoàn tiền/đối soát đang chờ | Có người duyệt thay không? Có vi phạm tự duyệt không? |
| Phiên đăng nhập, tác vụ nền và quyền lưu đệm | Khi nào quyền cũ thực sự ngừng được dùng? |

**Bàn giao trách nhiệm không đổi tác giả quá khứ.** Người nhận mới được ghi nhận là người tiếp tục công việc hoặc người được bàn giao; không thay tên người đã nhập, đã thu tiền hoặc đã phát hành trước đó.

Một luồng điều chuyển mẫu:

1. Người có quyền lập đề xuất kết thúc phân công cũ, tạo phân công mới và nêu thời điểm hiệu lực.
2. Hệ thống hiển thị danh sách ảnh hưởng, tách công việc có thể tự chuyển theo quy tắc và công việc cần quyết định.
3. Người phê duyệt kiểm tra phân công đích, lịch làm, xung đột và các quyền nhạy cảm.
4. Sau phê duyệt, hệ thống áp dụng tại mốc hiệu lực và ghi nhận từng kết quả bàn giao.
5. Quyền cũ ngừng có hiệu lực theo thời hạn đã xác định; phiên đang mở không được tiếp tục dùng quyền cũ chỉ vì chưa đăng xuất.
6. Các công việc chưa chuyển được phải vào danh sách ngoại lệ có người chịu trách nhiệm, không biến mất khỏi hàng đợi.

Ủy nhiệm tạm thời phải có người được ủy nhiệm, công việc hoặc quyền được ủy nhiệm, phạm vi, thời hạn, người duyệt và điều kiện kết thúc. Không cho mượn tài khoản để thay ca, vì khi đó không còn xác định được ai thực hiện giao dịch. Cơ chế truy vết cần lưu cả người thao tác thực tế lẫn căn cứ ủy nhiệm, không chỉ tên người ủy nhiệm.

## 8. Quy tắc kiểm tra cần làm rõ với cơ sở

### Kiểm tra khi tạo và duyệt phân công

- Nhân sự và đơn vị tồn tại, đang ở tình trạng được phép nhận phân công trong khoảng đề xuất.
- Chức trách được dùng tại đơn vị đó và phạm vi không vượt giới hạn người phê duyệt được phép cấp.
- Ngày bắt đầu nhỏ hơn ngày kết thúc khi có ngày kết thúc.
- Trùng hoàn toàn một phân công hiện có phải bị chặn hoặc được nhận diện rõ, không âm thầm tạo thêm một bản tương đương.
- Hai phân công khác đơn vị có thể cùng hiệu lực nếu cơ sở cho phép. Việc này không tự chứng minh lịch làm và lịch hẹn không xung đột.
- Mọi điều kiện đã được cơ sở yêu cầu xác nhận cho phạm vi phục vụ phải có trạng thái/căn cứ phù hợp. Hết thời hạn xác nhận cần tạo ảnh hưởng rõ ràng, không tự gia hạn.

### Kiểm tra khi nhận lịch và nhận việc

- Phân công bao phủ thời gian công việc theo quy tắc đã thống nhất.
- Ca làm, thời gian nghỉ, lịch nghỉ và năng lực nhận việc phù hợp.
- Nhân sự không bị đặt trùng qua hai đơn vị hoặc hai cơ sở chỉ vì mỗi nơi có một lịch riêng.
- Phòng, thiết bị hoặc nguồn lực khác cũng còn khả dụng nếu dịch vụ cần giữ đồng thời các nguồn lực đó.
- Giữ chỗ tạm có thời hạn, có trạng thái và được xử lý nhất quán khi hết hạn, xác nhận hoặc hủy.
- Hai yêu cầu đặt cùng lúc phải được kiểm tra tại lúc ghi nhận, không chỉ dựa trên màn hình vừa hiển thị còn chỗ.

Khi nguồn lực có năng lực lớn hơn một, cần mô tả đơn vị năng lực và số lượng tối đa. Không kết luận mọi khoảng chồng đều là lỗi, nhưng cũng không mặc định một người có thể phục vụ đồng thời nhiều lịch nếu chưa có quy tắc được duyệt.

### Kiểm tra lúc thực hiện thao tác nhạy cảm

Được cấp quyền lúc mở màn hình không bảo đảm còn quyền lúc bấm lưu. Cần đánh giá lại phân công, quyền và phiên bản bản ghi tại thời điểm xác nhận các thao tác như gộp hồ sơ, hoàn tiền hoặc phát hành bản điều chỉnh. Nếu hai người cùng thay đổi một phân công, người lưu sau phải được biết có xung đột thay vì âm thầm ghi đè bản đã duyệt.

## 9. Từ mô hình tới yêu cầu có thể nghiệm thu

BA nên ghi quy tắc dưới dạng có đầu vào, thời điểm đánh giá, kết quả và bằng chứng. Ví dụ:

| Quy tắc | Đầu vào kiểm tra | Kết quả mong đợi và bằng chứng |
|---|---|---|
| Phân công tương lai không cấp quyền sớm | Đã duyệt, bắt đầu 15/08; thao tác ngày 14/08 | Từ chối vì chưa tới hiệu lực; không thay đổi bản ghi đích |
| Hết hiệu lực làm ngừng quyền cũ | Phiên đã đăng nhập; phân công kết thúc lúc 12:00 | Thao tác nhạy cảm tại/sau 12:00 bị đánh giá lại và từ chối nếu không có căn cứ hợp lệ khác |
| Nhiều phân công không nhân đôi năng lực một người | Hai lịch cùng nhân sự, khác đơn vị, chồng giờ | Không xác nhận vượt năng lực đã được duyệt |
| Quyền và phạm vi phải khớp ngữ cảnh | Có quyền sửa tại CS01 nhưng chỉ có quyền xem tại CS02 | Không dùng quyền CS01 để sửa bản ghi CS02 |
| Gộp hồ sơ không mở rộng quyền chi tiết | Gộp một hồ sơ CS01 và một hồ sơ CS02 | Liên kết được bảo toàn; quyền xem từng lượt khám vẫn được kiểm tra |
| Hủy dịch vụ không xóa khoản thu | Đã thu 120.000; yêu cầu hủy hợp lệ | Thu gốc còn; điều chỉnh và hoàn có liên kết; không hoàn trùng |
| Bản điều chỉnh không ghi đè bản đã phát hành | Có kết quả phiên bản 1 và bản nháp sửa | Chỉ bản mới đã qua luồng duyệt mới có hiệu lực; giữ bản cũ và lịch sử |
| Bàn giao không đổi tác giả | Công việc của người hết phân công được chuyển | Giữ người đã thao tác; ghi người nhận tiếp và thời điểm bàn giao |

Không dùng thông báo “không đủ quyền” làm toàn bộ tiêu chí. Cần kiểm tra cả việc bản ghi không bị thay đổi, dữ liệu không bị lộ trong phản hồi, sự kiện bị từ chối được ghi nhận phù hợp và người dùng có hướng xử lý đúng phạm vi. Thông báo cho người không có quyền cũng không nên tiết lộ nội dung nhạy cảm của bản ghi bị chặn.

### Các trường hợp biên nên có trong bộ kiểm thử

- Phân công kết thúc đúng lúc bắt đầu lịch hẹn; lịch hẹn kéo dài qua mốc kết thúc.
- Nghỉ giữa ca, tạm dừng phân công và khôi phục trước ngày hết hiệu lực.
- Nhân sự có hai chức trách khác nhau ở hai cơ sở, trong đó chỉ một chức trách được phê duyệt hoàn tiền.
- Người lập đề nghị mất quyền trước khi người khác phê duyệt; người duyệt bị điều chuyển trong lúc đang mở màn hình.
- Hai người cùng sửa thời hạn phân công hoặc duyệt hai yêu cầu cạnh tranh năng lực.
- Đổi tên đơn vị nhưng các bản ghi cũ vẫn đối chiếu được theo mã và thời điểm.
- Kết thúc phân công khi còn lịch hẹn tương lai, kết quả chờ phát hành hoặc hoàn tiền chưa thực hiện.
- Tải tệp, gọi API hoặc chạy báo cáo với cùng tài khoản không được vượt quyền mà giao diện đang áp dụng.

## 10. Sản phẩm phân tích cần bàn giao

Để nhóm triển khai không phải đoán cách gán người và cấp quyền, bộ tài liệu của bài toán nên có:

1. **Từ điển khái niệm** phân biệt nhân sự, tài khoản, trực thuộc, phân công phục vụ, chức trách, quyền, phạm vi, ca làm và năng lực.
2. **Mô hình quan hệ và thời gian** chỉ ra định danh, hiệu lực, phiên bản và tham chiếu từ giao dịch quá khứ.
3. **Ma trận hành động – bản ghi – phạm vi** cho các luồng đặt lịch, tiếp nhận, dịch vụ, kết quả, thuốc, viện phí và bảo hiểm có trong hệ thống. Chỉ bổ sung quyền cấp phát thuốc theo luồng nghiệp vụ đã được cơ sở xác nhận; không suy từ vai trò dịch vụ hoặc thu ngân.
4. **Luồng phê duyệt và ngoại lệ** cho tạo/sửa/kết thúc phân công, ủy nhiệm, bàn giao, cấp quyền nhạy cảm và truy cập ngoài phạm vi thông thường nếu có.
5. **Danh sách ảnh hưởng khi thay đổi nhân sự** với người chịu trách nhiệm xử lý từng loại công việc đang mở.
6. **Bộ dữ liệu và tiêu chí nghiệm thu** có ca hợp lệ, bị từ chối, đồng thời và sát mốc thời gian; dùng dữ liệu giả lập thay vì hồ sơ người bệnh thật.

Điểm cốt lõi là không biến thao tác “gán nhân sự vào đơn vị” thành một ô danh mục đơn giản. Mỗi phân công vừa tạo khả năng nhận việc, vừa giới hạn trách nhiệm và dữ liệu được tiếp cận trong một khoảng thời gian. Mô hình tốt giữ được lịch sử người đã làm, xác định đúng người được làm tiếp và không để thay đổi tổ chức làm sai lịch hẹn, kết quả hay phần viện phí từng bên phải chịu.

## Sản phẩm mẫu: điều chuyển nhân sự nhưng không làm mất trách nhiệm đang mở

### Bối cảnh và dữ liệu đầu vào

Đây là **ca độc lập**, không cộng dữ liệu với bốn bài thực hành CS01. Cơ sở giả lập M01 dùng múi giờ `UTC+07:00`, ngày 14/08/2026 và khoảng nửa mở. Nhân sự `NS-M01` đang có phân công tiếp nhận `PC-M01` đã duyệt tại `TN-M01` từ 08:00 đến 16:00; ca làm 08:00–16:00 bao phủ cả phương án điều chuyển trong cùng cơ sở M01. Đề xuất điều chuyển là kết thúc phân công này lúc 12:00 và mở `PC-M02` tại `TN-M02` từ 12:00 đến 16:00. Mỗi phân công cho phép đặt lịch, mở lượt khám và cập nhật nhiệm vụ tiếp nhận đúng đơn vị, không cho phép sửa kết quả hay duyệt hoàn tiền.

`NS-M02` được quyền duyệt phân công và phương án bàn giao tại M01, nhưng không được tự xử lý nghiệp vụ thay người tiếp nhận. `NS-M03` có phân công tiếp nhận đã duyệt tại TN-M01 từ 11:00 đến 16:00; được nhận nhiệm vụ bàn giao theo quy trình của M01, có ca làm bao phủ và năng lực đặt lịch bằng một. Đầu mối có trách nhiệm đã xác nhận điều kiện phục vụ của cả hai nhân sự.

Danh sách ảnh hưởng có đúng hai đối tượng: lịch `LH-M01` lúc 12:10–12:30 tại TN-M01 đang giữ NS-M01 và nhiệm vụ tiếp nhận `NV-M02` thuộc lượt khám `LK-M02` mở lúc 11:45, còn đang xử lý. Giả định kiểm tra cuối cùng cho thấy NS-M03 trống 12:10–12:30 và không có xung đột nguồn lực khác. M01 cho phép chuyển người phục vụ trên lịch giữ nguyên mã, đồng thời ghi lại thông tin thay đổi và xử lý thông báo theo luồng của cơ sở.

### Kịch bản đầu–cuối và đầu ra đã hoàn tất

1. Lúc 11:50, người quản trị phân công lập đề xuất, nêu lý do và xuất danh sách ảnh hưởng; chưa sửa trực tiếp phân công đang có hiệu lực.
2. NS-M02 kiểm tra quyền người nhận, ca làm, năng lực và hai công việc còn mở, rồi duyệt thời điểm 12:00 cùng phương án bàn giao cụ thể cho NS-M03. Bước này không cấp thêm quyền chuyên môn, gộp hồ sơ hoặc viện phí cho bất kỳ ai.
3. Tại 12:00, hệ thống kết thúc PC-M01, đưa PC-M02 vào hiệu lực và thực hiện phương án đã duyệt. Khi xác nhận thay người trên LH-M01, kiểm tra lại khả dụng của NS-M03; ghi nhiệm vụ NV-M02 được bàn giao từ NS-M01 sang NS-M03. Mỗi cập nhật có trạng thái và bằng chứng riêng, không chỉ một cờ “đã điều chuyển”.
4. Trong nhánh thành công, NS-M03 tiếp tục và hoàn tất NV-M02 lúc 12:05, sau đó phục vụ lịch đã nhận lúc 12:10; NS-M01 chỉ thao tác tiếp nhận tại TN-M02 theo PC-M02. Một yêu cầu cập nhật LK-M02 từ tài khoản NS-M01 lúc 12:05 bị từ chối vì không còn căn cứ phạm vi TN-M01; không làm thay đổi lượt khám.
5. Đối soát danh sách ảnh hưởng: hai công việc đều có người tiếp tục hợp lệ, các thông báo chuyển người được theo dõi theo quy trình M01, các hành động trước 12:00 vẫn ghi đúng tác giả NS-M01.

**Sản phẩm đầu ra — bảng trạng thái bàn giao tại 12:05:**

| Bản ghi | Trạng thái/giá trị sau xử lý | Bằng chứng phải tra lại được |
|---|---|---|
| PC-M01 | Đã duyệt; hết hiệu lực lúc 12:00 tại TN-M01 | Phiên bản trước, quyết định thay đổi, người duyệt và thời điểm ghi nhận |
| PC-M02 | Đã duyệt; đang hiệu lực 12:00–16:00 tại TN-M02 | Người được phân công là NS-M01; chỉ bộ quyền tiếp nhận tại TN-M02 |
| LH-M01 | Giữ mã, đơn vị và giờ; người phục vụ là NS-M03 | Người phục vụ trước/sau, căn cứ duyệt, lần kiểm tra khả dụng và trạng thái thông báo |
| LK-M02 / NV-M02 | Giữ mã lượt khám; nhiệm vụ tiếp nhận được NS-M03 tiếp tục | NS-M01 vẫn là tác giả các thao tác cũ; lưu người giao, người nhận và mốc bàn giao |
| Yêu cầu NS-M01 lúc 12:05 | Bị từ chối, không cập nhật LK-M02 | Hành động, bản ghi, căn cứ hết phạm vi và kết quả; không đưa dữ liệu nhạy cảm vào thông báo lỗi |

**Tiêu chí nghiệm thu Given–When–Then của sản phẩm:**

| Mã | Given — điều kiện | When — hành động | Then — kết quả phải kiểm chứng |
|---|---|---|---|
| AC-M01 | PC-M02 đã duyệt nhưng chưa tới 12:00 | NS-M01 yêu cầu thao tác theo PC-M02 lúc 11:59 | Không dùng PC-M02 để cấp quyền sớm; bản ghi đích không đổi |
| AC-M02 | PC-M01 kết thúc, PC-M02 bắt đầu đúng 12:00 | Đánh giá thao tác tiếp nhận lúc 12:00 | PC-M01 không còn cấp quyền; PC-M02 chỉ cấp quyền tại TN-M02 nếu các điều kiện còn lại đạt |
| AC-M03 | LH-M01 đang giữ NS-M01 và NS-M03 còn khả dụng | Xác nhận phương án đổi người đã duyệt | Lịch vẫn chỉ có một giữ chỗ hiệu lực; lưu liên kết thay đổi, không tạo lịch thứ hai |
| AC-M04 | NV-M02 được bàn giao hợp lệ | NS-M03 tiếp tục nhiệm vụ | Lưu người thao tác mới; tác giả dữ liệu trước bàn giao không đổi |
| AC-M05 | NS-M01 không còn phân công TN-M01 | Gửi yêu cầu cập nhật LK-M02 lúc 12:05 | Từ chối ở bước xử lý dù màn hình cũ còn mở; không lộ thêm dữ liệu ngoài phạm vi |
| AC-M06 | Phương án đổi người đã được áp dụng thành công | Cùng yêu cầu bàn giao được gửi lại | Trả đúng kết quả đã xử lý; không tạo thêm lịch, phân công hoặc sự kiện bàn giao nghiệp vụ trùng |

### Ba quyết định thiết kế và nhánh ngoại lệ

- **Giữ người ổn định, tách phân công có thời hạn:** PC-M01 và PC-M02 cùng tham chiếu NS-M01, vì nơi phục vụ thay đổi chứ không tạo ra một người mới. Khoảng nửa mở bảo đảm quyền cũ dừng đúng 12:00 mà không cấp đồng thời hai phạm vi từ một bản ghi đã bị sửa đè.
- **Bàn giao theo công việc, không đổi tác giả:** LH-M01 giữ mã lịch, LK-M02 giữ mã lượt khám và NV-M02 giữ lịch sử xử lý. Cách này cho phép truy nguyên ai làm trước/sau, không biến điều chuyển nhân sự thành gộp hồ sơ hoặc mở lượt khám mới.
- **Duyệt phương án khác xác nhận thực thi:** Khả dụng và quyền được kiểm tra lại khi ghi nhận. Người duyệt phân công không tự có quyền xử lý dịch vụ, viện phí hay xem toàn bộ nội dung lượt khám chỉ vì đang duyệt bàn giao.

**Ngoại lệ:** Nếu lúc xác nhận NS-M03 vừa bị giữ bởi một lịch khác hoặc đã mất quyền, AC-M03 không đạt. Không ghi “bàn giao xong” và không giữ quyền cũ của NS-M01 quá 12:00 để che lỗi. Theo quy trình giả lập M01, công việc chưa chuyển được vào hàng đợi ngoại lệ do NS-M02 điều phối, vẫn giữ lịch sử và liên kết; NS-M02 phải chọn người có phân công hợp lệ hoặc phương án đổi lịch được duyệt, không tự nhận việc bằng quyền quản trị. Các phần áp dụng thành công được ghi riêng; phần chưa xong có chủ trách nhiệm và trạng thái chờ, không mất khỏi danh sách ảnh hưởng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thay đơn vị ngay trên hồ sơ nhân sự rồi dùng đơn vị mới cho mọi giao dịch cũ | Gộp người và phân công thành một dữ liệu; báo cáo và tác giả quá khứ bị hiểu sai | Giữ mã nhân sự; đóng khoảng cũ, tạo phân công/phiên bản mới và lưu ngữ cảnh giao dịch cũ. Sai: dịch vụ hôm qua chuyển đơn vị theo người hôm nay → Đúng: dịch vụ giữ đơn vị tại lúc xử lý |
| Coi trạng thái “đã duyệt” là được làm ngay, kể cả trước ngày bắt đầu hoặc đang tạm dừng | Không xét hiệu lực và điều kiện sẵn sàng; cấp quyền sớm hoặc tiếp tục nhận việc khi đã nghỉ | Đánh giá trạng thái duyệt, khoảng hiệu lực, tạm dừng và ca làm riêng; thử thao tác trước, tại và sau mốc hiệu lực |
| Ghép quyền hoàn tiền tại CS01 với quyền xem CS02 để cho phép hoàn tại CS02 | Kết hợp quyền và phạm vi từ hai phân công không tương ứng; phát sinh hành động chưa từng được cấp | Ghi rõ phân công làm căn cứ cho từng quyết định. Chỉ cho phép khi cùng ngữ cảnh hợp lệ bao phủ hành động và bản ghi CS02 |
| Mỗi đơn vị tự giữ lịch của cùng nhân sự mà không đối chiếu toàn cơ sở | Nhầm nhiều phân công với nhiều năng lực độc lập; hai lịch chồng đều được xác nhận | Dùng mã nguồn lực chung; kiểm tra tổng các giữ chỗ hiệu lực lúc xác nhận. Với năng lực một, hai lịch chồng khác đơn vị vẫn phải có một yêu cầu bị chặn |
| Đổi người phụ trách bằng cách thay tên người đã nhập/ký trên dữ liệu cũ | Trộn bàn giao trách nhiệm với tác giả; không xác định được người thực hiện thực tế | Giữ người thao tác cũ, thêm sự kiện bàn giao và người tiếp tục. Không cho mượn tài khoản khi thay ca |
| Cấp trọn bộ quyền “quản lý” cho người duyệt phân công hoặc người thay ca | Không tách quản trị tổ chức khỏi quyền nghiệp vụ; có thể tự duyệt gộp, hoàn hoặc phát hành ngoài phạm vi | Tách quyền quản trị, quyền đề nghị và quyền duyệt theo đối tượng; giới hạn ủy nhiệm về công việc, đơn vị và thời hạn |
| Hủy chỉ định đã thu tiền bằng cách xóa khoản thu hoặc hoàn cả phần bảo hiểm chưa nhận | Nhầm trạng thái dịch vụ, nghĩa vụ từng bên và tiền thực nhận; sổ đối soát sai, hoàn vượt tiền | Giữ thu gốc; tách xác nhận hủy, điều chỉnh nghĩa vụ và hoàn đã thực hiện. Ca C chỉ hoàn người bệnh 120.000 đồng, điều chỉnh dòng bảo hiểm chờ 480.000 đồng |
| Cho người duyệt gộp/hoàn sửa kết quả đã phát hành bằng thao tác ghi đè | Nhầm quyền phê duyệt ở các luồng và bỏ kiểm soát phiên bản; mất dấu vết điều chỉnh | Yêu cầu quyền điều chỉnh riêng tại đơn vị, người kiểm soát phù hợp và phiên bản mới có lý do; giữ bản cũ cùng trạng thái giao nhận |

## Bài thực hành

### Dữ kiện chung của cơ sở CS01

Cơ sở giả lập CS01 sử dụng múi giờ `UTC+07:00`. Các dữ kiện sau chỉ dùng cho bài tập này:

| Mã | Nhân sự | Phân công/phạm vi đã được duyệt |
|---|---|---|
| `NS-001` | Lan | Tiếp nhận tại `TN-CS01`; được đặt lịch, mở lượt khám và đề nghị gộp hồ sơ; không được phê duyệt gộp |
| `NS-002` | Bình | Xử lý nhóm dịch vụ DV-A tại `DV-CS01` và `DV-CS02`; hai phân công có hiệu lực ngày 14/08/2026 |
| `NS-003` | Hạnh | Kiểm soát phát hành và lập bản điều chỉnh kết quả tại `DV-CS01` theo luồng đã duyệt |
| `NS-004` | Dung | Thu ngân tại `VP-CS01`; được thu tiền và lập đề nghị hoàn, không được duyệt đề nghị của chính mình |
| `NS-005` | Vy | Đối soát bảo hiểm tại CS01; chỉ xem các trường phục vụ hồ sơ đối soát được giao |
| `NS-006` | Nam | Duyệt gộp hồ sơ và duyệt đề nghị hoàn tại CS01 theo hai quyền đã cấp riêng; không có quyền sửa kết quả |

Các nhân sự trên không có quyền nào ngoài phạm vi được nêu trong bài tập. Nhóm DV-A chỉ là nhãn dịch vụ giả lập, không hàm ý kỹ thuật y khoa. Bình có năng lực đặt lịch bằng một; hai lịch đang xác nhận không được chồng nhau, kể cả khác đơn vị. Các khoảng lịch là nửa mở. Bốn ca dưới đây độc lập về người bệnh và giao dịch, không cộng dồn số tiền giữa các ca.

### Bài 1 — Ca A: hai đơn vị đặt cùng một người (cơ bản)

- Phân công Bình tại cả DV-CS01 và DV-CS02 bao phủ khoảng 08:00–12:00 ngày 14/08/2026.
- Ca sẵn sàng của Bình trong ví dụ cũng là 08:00–12:00. Hai đơn vị dùng chung dữ liệu năng lực của Bình.
- Lịch `LH-A01` tại DV-CS01 đã xác nhận, giữ Bình từ 09:00 đến 09:30.
- Một yêu cầu mới `LH-A02` tại DV-CS02 muốn giữ Bình từ 09:20 đến 09:40 cùng ngày.
- Không xét thời gian di chuyển trong phép thử này; nếu dùng dữ kiện để thiết kế vận hành thực tế phải bổ sung quy tắc di chuyển giữa hai cơ sở.

**Yêu cầu người học:** Xác định yêu cầu mới bị chặn bởi quy tắc nào; phân công nào có hợp lệ nhưng chưa đủ để được đặt; cách xử lý nếu hai yêu cầu cùng được gửi khi màn hình đều đang hiện trống. Xét thêm một yêu cầu tại CS01 từ 09:30 đến 10:00 và nêu điều kiện cần kiểm tra ngoài xung đột nhân sự.

**Đầu ra Bài 1:** Bảng quyết định cho yêu cầu 09:20–09:40 và 09:30–10:00, kèm một tiêu chí Given–When–Then cho hai yêu cầu đồng thời.

### Bài 2 — Ca B: gộp hai hồ sơ người bệnh nghi trùng (liên cơ sở)

- `NB-B01` và `NB-B02` được hệ thống gợi ý nghi trùng. Tên hoặc số điện thoại trùng chỉ là tín hiệu tìm kiếm, chưa phải bằng chứng đủ để gộp.
- `NB-B01` có lịch hẹn `LH-B01` tại CS01. `NB-B02` có lượt khám `LK-B02` tại CS02 và chỉ định `CD-B02` gắn với lượt khám đó.
- Lan chỉ có phân công tiếp nhận tại CS01. Lan được lập đề nghị nhưng không được tự phê duyệt gộp.
- Trong ca này, đầu mối phụ trách định danh đã xác minh bằng quy trình của cơ sở rằng hai mã cùng một người; Nam được giao quyền phê duyệt việc gộp liên cơ sở cho đúng cặp này. Quyền tiếp nhận của Lan không thay đổi.
- Cơ sở chọn `NB-B01` làm mã sử dụng tiếp. Mã `NB-B02` phải còn khả năng tra cứu như mã cũ dẫn đến mã sử dụng tiếp.

**Yêu cầu người học:** Mô tả phân tách người đề nghị/người duyệt; chỉ ra những liên kết cần giữ; xác định Lan có được mở nội dung của `LK-B02` chỉ vì gộp xong hay không. Nêu dữ liệu cần lưu để truy nguyên hoặc xử lý trường hợp phát hiện gộp nhầm theo quy trình được cơ sở phê duyệt.

**Đầu ra Bài 2:** Luồng đề nghị–xác minh–duyệt, bảng liên kết trước/sau gộp và quyết định quyền xem của Lan; liệt kê dấu vết cần giữ để xử lý gộp nhầm.

### Bài 3 — Ca C: hủy dịch vụ đã ghi nhận thu một phần (đối chiếu tiền)

- Chỉ định `CD-C01` tại CS01 có giá trị giả lập 600.000 đồng, chưa thực hiện, chưa có kết quả.
- Bảng phân bổ hiện tại đã được xác nhận trong ca học: người bệnh chịu 120.000 đồng; bên bảo hiểm chịu 480.000 đồng. Khoản bảo hiểm mới ở trạng thái chờ đối soát, chưa nhận tiền. Đây không phải công thức quyền lợi dùng ngoài bài tập.
- Dung đã ghi nhận thu từ người bệnh 120.000 đồng, có giao dịch `TH-C01`.
- Đơn vị thực hiện đã gửi đề nghị hủy có lý do. Theo luồng của ca học, người phụ trách dịch vụ có quyền xác nhận hủy dịch vụ; Dung lập đề nghị hoàn; Nam phê duyệt hoàn. Chỉ hủy thành công khi các bước kiểm tra và cập nhật liên quan được xử lý theo trạng thái quy định.
- Giả định sau khi được duyệt hủy thì dịch vụ không còn nghĩa vụ thanh toán; không có phí hủy. Không có giao dịch nào khác trong ca này.

**Yêu cầu người học:** Phân biệt người được hủy chỉ định với người được duyệt hoàn tiền. Tính số tiền thực tế cần hoàn cho từng bên. Nêu các bản ghi điều chỉnh cần có, cách giữ giao dịch thu gốc và việc Vy được xem gì khi đối soát.

**Đầu ra Bài 3:** Bảng nghĩa vụ và tiền thực nhận/hoàn theo từng bên, luồng phân quyền hủy–hoàn–đối soát và cách nhận diện yêu cầu hủy gửi lại.

### Bài 4 — Ca D: điều chỉnh kết quả đã phát hành (thiết kế ngoại lệ)

- Kết quả `KQ-D01`, phiên bản 1, thuộc chỉ định `CD-D01` đã phát hành tại DV-CS01.
- Hạnh có quyền lập bản điều chỉnh theo luồng của cơ sở; Nam không có quyền này.
- Lý do điều chỉnh trong ca học là sửa lỗi nhãn hiển thị của tài liệu, không thay đổi dữ liệu chuyên môn. Không yêu cầu người học xác định nội dung y khoa đúng hay sai.
- Luồng giả lập yêu cầu một người kiểm soát khác, được cấp quyền phù hợp tại DV-CS01, duyệt bản điều chỉnh. Người đó chưa được phân công trong danh sách dữ kiện chung.
- Kết quả phiên bản 1 đã được đưa vào hàng đợi trả cho người bệnh; trạng thái giao nhận phải được kiểm tra để xác định ai cần nhận thông tin cập nhật theo quy trình của cơ sở.

**Yêu cầu người học:** Xác định việc nào Hạnh được làm ngay, việc nào đang bị chặn. Nêu cách bổ sung người duyệt mà không cấp cho Nam quyền không liên quan. Mô tả phiên bản, lý do, dấu vết phê duyệt và xử lý việc trả lại kết quả sau điều chỉnh.

**Đầu ra Bài 4:** Bảng việc được làm/đang bị chặn, điều kiện bổ sung người duyệt và luồng phiên bản–giao nhận cho cả hai trường hợp bản cũ chưa gửi/đã gửi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1 — Ca A

`LH-A02` chồng `LH-A01` trong khoảng 09:20–09:30. Cả hai phân công có thể hợp lệ nhưng cùng dùng một năng lực của Bình. Hệ thống phải từ chối giữ chỗ mới hoặc đưa vào phương án đổi lịch đã được người có trách nhiệm chọn; không âm thầm bỏ lịch đã xác nhận.

Kiểm tra xung đột phải tổng hợp theo mã nhân sự/nguồn lực dùng chung, không chỉ theo đơn vị. Với hai yêu cầu đồng thời, bước xác nhận ghi dữ liệu phải bảo vệ việc giữ năng lực nhất quán; kết quả mong đợi là không quá một lịch được xác nhận cho cùng năng lực trong khoảng chồng. Yêu cầu bị từ chối nhận thông báo cập nhật để chọn lại, thay vì báo thành công rồi sửa sau.

Khoảng 09:30–10:00 không chồng 09:00–09:30 theo quy ước biên của ca này. Tuy vậy vẫn cần kiểm tra ca sẵn sàng, phân công cho toàn bộ khoảng mới, nhóm dịch vụ, các giữ chỗ khác và nguồn lực bổ sung. Kết luận “không chồng lịch Bình” chưa đồng nghĩa “đủ mọi điều kiện nhận lịch”.

| Yêu cầu | Xung đột với LH-A01 | Quyết định |
|---|---|---|
| LH-A02, 09:20–09:40 | Chồng 09:20–09:30 | Chặn xác nhận với năng lực một, dù phân công DV-CS02 hợp lệ |
| Tại CS01, 09:30–10:00 | Không chồng theo khoảng nửa mở | Chỉ được xác nhận sau khi đạt các kiểm tra khả dụng còn lại |

**Tiêu chí đồng thời:** Given chưa có lịch được xác nhận trong khoảng thử và hai yêu cầu chồng cùng giữ Bình với năng lực một, When hai đơn vị xác nhận đồng thời, Then không quá một yêu cầu được xác nhận; yêu cầu còn lại không có giữ chỗ hiệu lực và nhận kết quả để chọn lại. Đây là phép thử đồng thời độc lập với lịch LH-A01 đã xác nhận, tránh nhầm rằng hai yêu cầu mới được quyền tranh chỗ mà lịch cũ đang giữ.

### Đáp án Bài 2 — Ca B

Lan lập đề nghị; Nam phê duyệt theo quyền dành riêng cho ca gộp liên cơ sở. Hệ thống cần lưu căn cứ xác minh, mã giữ lại, mã cũ, người đề nghị, người duyệt, thời gian và các liên kết bị tác động. Không coi thao tác gộp là xóa hồ sơ nguồn.

`LH-B01` vẫn là lịch hẹn, `LK-B02` vẫn là lượt khám tại CS02, `CD-B02` vẫn gắn đúng lượt khám và đơn vị của nó. Việc chuyển liên kết về mã người bệnh sử dụng tiếp không tạo thêm lịch hẹn, không hợp nhất hai lượt khám và không thay mã chỉ định. Cần phát hiện các xung đột định danh hoặc dữ liệu cần xử lý thay vì chọn ngẫu nhiên một giá trị.

Quyền xem nội dung tiếp tục đánh giá theo từng bản ghi/công việc sau gộp. Lan không được mở nội dung của `LK-B02` chỉ vì bây giờ cùng thuộc một mã người bệnh. Thông tin tối thiểu phục vụ định danh phải được giới hạn riêng với dữ liệu chi tiết của lượt khám. Nếu cần xử lý gộp nhầm, phải có lịch sử liên kết và quyết định đủ để đầu mối được phép đánh giá cách phục hồi; không mặc định có thể tách tự động mọi giao dịch phát sinh sau gộp.

| Liên kết | Trước gộp | Sau gộp |
|---|---|---|
| LH-B01 | Thuộc NB-B01 tại CS01 | Giữ nguyên mã, loại bản ghi và liên kết NB-B01 |
| LK-B02 | Thuộc NB-B02 tại CS02 | Liên kết người bệnh sử dụng tiếp NB-B01; giữ mã lượt khám và ngữ cảnh CS02 |
| CD-B02 | Thuộc LK-B02 | Tiếp tục thuộc LK-B02; không đổi mã hoặc nhập vào LH-B01 |
| Mã NB-B02 | Mã hồ sơ đang được xem xét gộp | Tra cứu như mã cũ dẫn tới NB-B01; lưu quyết định và lịch sử liên kết |

Luồng đúng là Lan đề nghị → đầu mối định danh xác minh → Nam kiểm tra đúng quyền gộp liên cơ sở rồi duyệt → hệ thống cập nhật liên kết và kiểm tra quyền theo từng bản ghi. Gộp nhầm cần được xử lý theo quyết định được phép với ảnh hưởng sau gộp đã được rà soát, không xóa lịch sử quyết định gộp.

### Đáp án Bài 3 — Ca C

Phê duyệt hủy dịch vụ và phê duyệt hoàn tiền là hai quyết định khác nhau. Chức trách thu ngân không làm Dung thành người có quyền xác nhận hủy dịch vụ; quyền duyệt hoàn cũng không cho Nam sửa trạng thái dịch vụ ngoài phạm vi được cấp.

| Bên | Nghĩa vụ trước hủy | Tiền đã thực nhận từ bên đó | Nghĩa vụ sau hủy | Xử lý tiền/dòng đối soát |
|---|---:|---:|---:|---|
| Người bệnh | 120.000 | 120.000 | 0 | Hoàn 120.000 sau phê duyệt và thực hiện thành công |
| Bảo hiểm | 480.000 | 0 | 0 | Điều chỉnh/thu hồi dòng chờ đối soát 480.000; không phát sinh hoàn tiền đã nhận |
| Tổng | 600.000 | 120.000 | 0 | Ghi giảm nghĩa vụ 600.000; tiền thực hoàn chỉ 120.000 |

Không hoàn 600.000 đồng cho người bệnh và không báo đã hoàn cho bảo hiểm 480.000 đồng khi chưa nhận khoản đó. `TH-C01` phải còn nguyên để đối chiếu; giao dịch hoàn có tham chiếu về giao dịch thu, chỉ định, quyết định và người phê duyệt. Nếu thực hiện hoàn thất bại, ghi rõ còn nghĩa vụ hoàn 120.000 đồng, không đánh dấu đã hoàn chỉ vì đề nghị được duyệt.

Vy được thấy các dòng tiền, căn cứ điều chỉnh và dữ liệu cần thiết cho hồ sơ được giao. Vai trò đối soát không tự mở quyền sửa kết quả hoặc truy cập mọi dữ liệu chuyên môn. Nếu gửi yêu cầu hủy lặp lại, hệ thống không được tạo lần hoàn thứ hai hay ghi giảm nghĩa vụ lần nữa.

Luồng phân quyền là người phụ trách dịch vụ xác nhận hủy đúng quyền → cập nhật nghĩa vụ và dòng bảo hiểm → Dung lập đề nghị hoàn → Nam duyệt → người có quyền thực hiện hoàn ghi nhận kết quả tiền → Vy đối soát phần được giao. Dữ kiện chưa xác định ai được thực hiện chi hoàn; không tự coi Dung có quyền đó chỉ vì là thu ngân. Nếu chưa có người thực hiện đủ quyền, số tiền 120.000 đồng vẫn là nghĩa vụ chờ hoàn, không phải tiền đã chi.

Cùng một yêu cầu hủy/hoàn cần có mã tham chiếu ổn định, liên kết CD-C01 và TH-C01 cùng kết quả xử lý đã lưu. Khi gửi lại, tra trạng thái trước khi tác động tiền/dòng đối soát; nếu lần trước hoàn thất bại thì tiếp tục xử lý nghĩa vụ còn mở theo luồng, không tạo một nghĩa vụ hoàn mới.

### Đáp án Bài 4 — Ca D

Hạnh có thể lập bản điều chỉnh và nêu lý do trong phạm vi đã cấp. Chưa có người kiểm soát khác đủ quyền thì chưa được phát hành bản điều chỉnh; không tự cấp quyền cho chính Hạnh để vượt kiểm soát và không dùng Nam chỉ vì Nam duyệt được hoàn tiền.

Cần tạo/duyệt phân công và quyền phù hợp cho một người thực sự được cơ sở cho phép, đúng đơn vị và thời hạn; hoặc chuyển đến luồng kiểm soát đã được duyệt nếu có. Phải kiểm tra hiệu lực khi người đó phê duyệt, không chỉ khi chọn tên vào danh sách.

Phiên bản 1 vẫn được giữ, có dấu hiệu đã được thay thế sau khi phiên bản mới phát hành. Phiên bản mới tham chiếu bản cũ, lưu lý do, người lập, người duyệt và thời điểm phát hành. Bản nháp điều chỉnh chưa được hiển thị như kết quả đã có hiệu lực. Màn hình và tài liệu trả kết quả phải chỉ rõ phiên bản hiện hành, tránh hai bản cùng trông như bản mới nhất.

Kiểm tra hàng đợi/giao nhận để biết phiên bản cũ đã gửi hay chưa. Hệ thống xử lý thay thế hoặc thông báo cập nhật theo luồng được phê duyệt, lưu trạng thái xử lý và người chịu trách nhiệm; không xóa bằng chứng phiên bản cũ từng được trả. Nhật ký nghiệp vụ không cần chứa nội dung chẩn đoán hoặc điều trị để chứng minh việc sửa nhãn trong ca này.

| Việc / trạng thái | Được làm hoặc đang bị chặn | Điều kiện và bước tiếp theo |
|---|---|---|
| Lập bản nháp điều chỉnh v2 từ v1 | Hạnh được lập, nêu lý do sửa nhãn; chưa có hiệu lực | Giữ liên kết CD-D01 và KQ-D01/v1; người lập không tự thay vai người kiểm soát khác |
| Duyệt/phát hành v2 | Đang bị chặn do thiếu người kiểm soát khác đủ quyền | Đầu mối có thẩm quyền duyệt phân công/quyền cho người phù hợp tại DV-CS01; kiểm tra lại hiệu lực lúc duyệt |
| Khi v2 đã được phát hành hợp lệ, v1 chưa giao | Chuyển hàng đợi trả sang v2 theo luồng đã duyệt | Lưu việc thay thế mục giao nhận và trạng thái gửi; không để tác vụ cũ tiếp tục trả v1 như bản hiện hành |
| Khi v2 đã được phát hành hợp lệ, v1 đã giao | Giữ bằng chứng lần giao v1; mở bước cập nhật/trả lại v2 theo quy trình | Xác định bên đã nhận và đầu mối chịu trách nhiệm; lưu kết quả thông báo/giao nhận, không báo hoàn tất chỉ vì đã xếp hàng |

Như vậy luồng phiên bản là v1 đã phát hành → v2 bản nháp có lý do → người kiểm soát khác duyệt → v2 phát hành và v1 được đánh dấu thay thế → xử lý giao nhận theo một trong hai nhánh ở bảng. Nếu bước duyệt còn bị chặn, không giả lập đã phát hành hoặc đã trả v2.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hồ sơ nhân sự, tài khoản và phân công cần có định danh riêng, dù giao diện có thể hiển thị chúng trên cùng một màn hình?
2. Một phân công “đã duyệt” có những lý do nào khiến chưa được nhận việc, ngoài việc tài khoản bị khóa?
3. Quyền xem báo cáo của đơn vị cha có đủ để mở từng kết quả của đơn vị con không? BA cần ghi điều gì để tránh suy diễn?
4. Điều gì xảy ra nếu chỉ lưu ngày hiệu lực điều chuyển mà bỏ thời điểm hệ thống thực sự nhận thay đổi?
5. Vì sao kiểm tra quyền khi mở màn hình chưa đủ cho thao tác xác nhận nhạy cảm? Kết quả từ chối cần chứng minh thêm điều gì ngoài thông báo lỗi?
6. Một nhân sự được ủy nhiệm thay ca có nên đăng nhập bằng tài khoản người ủy nhiệm không? Cần lưu những ai trong dấu vết?
7. Mô hình tham chiếu PractitionerRole hoặc Schedule có tự quyết định quyền truy cập và quyền lợi bảo hiểm của cơ sở không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Ba đối tượng có vòng đời khác nhau:** nhân sự là người ổn định, tài khoản có thể bị khóa/thay đổi, phân công thay đổi theo đơn vị và thời gian. Tách định danh giúp thêm nơi phục vụ mà không nhân đôi người, đồng thời giữ giao dịch cũ khi khóa tài khoản.
2. **Có thể chưa tới ngày bắt đầu, đã hết hiệu lực hoặc đang tạm dừng;** ca làm, năng lực, phạm vi dịch vụ hay căn cứ đủ điều kiện cũng có thể chưa đạt. Duyệt là quyết định tổ chức, không thay thế kiểm tra khả dụng và điều kiện của công việc.
3. **Không tự động đủ.** BA phải ghi cơ chế kế thừa cho từng hành động, loại bản ghi và giới hạn dữ liệu đã được cơ sở duyệt. Xem số tổng hợp không đồng nghĩa xem từng nội dung chi tiết.
4. **Mất khả năng phân biệt quyết định hồi tố với điều hệ thống biết lúc giao dịch.** Cần giữ cả thời điểm hiệu lực và thời điểm ghi nhận, cùng lý do/phê duyệt; không dùng cập nhật lùi ngày để âm thầm hợp thức hóa hành động trước đó.
5. **Quyền hoặc phiên bản bản ghi có thể đổi trong lúc màn hình đang mở.** Khi xác nhận phải đánh giá lại; nếu từ chối, chứng minh bản ghi không đổi, dữ liệu không bị lộ trong phản hồi và sự kiện được ghi nhận phù hợp để truy vết.
6. **Không.** Người thay ca dùng tài khoản của chính mình; dấu vết lưu người thao tác thực tế, người ủy nhiệm và căn cứ ủy nhiệm, phạm vi, thời hạn, người duyệt theo quy trình. Như vậy trách nhiệm không bị gán nhầm cho người vắng mặt.
7. **Không.** PractitionerRole và Schedule là mô hình tham khảo cho vai trò/phạm vi và lịch nguồn lực, không phải bộ quyền hoàn chỉnh hay công thức chi trả. Cơ sở vẫn phải xác nhận chính sách truy cập và căn cứ phân bổ nghĩa vụ từng bên riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhân sự giữ mã ổn định; thêm nơi phục vụ tạo phân công, không nhân đôi người hoặc đổi tác giả dữ liệu cũ.
- [ ] Từng phân công có đơn vị/cơ sở, chức trách, phạm vi, khoảng hiệu lực, trạng thái duyệt và căn cứ xác nhận điều kiện phục vụ.
- [ ] Phép thử tại mốc bắt đầu/kết thúc, trong lúc tạm dừng và trước ngày hiệu lực cho kết quả đúng theo quy ước múi giờ và khoảng nửa mở.
- [ ] Ma trận quyền chỉ rõ hành động–bản ghi–phạm vi; quyền từ CS01 không bị ghép sai với phạm vi CS02, kể cả qua tải tệp hay API.
- [ ] Kiểm tra đặt lịch dùng chung mã nhân sự/nguồn lực qua nhiều đơn vị, gồm ca làm, năng lực và nguồn lực bổ sung; hai yêu cầu đồng thời không xác nhận vượt năng lực.
- [ ] Quyền nhạy cảm được kiểm tra lại lúc xác nhận; người vừa hết phân công không tiếp tục thao tác chỉ vì phiên đăng nhập vẫn mở.
- [ ] Danh sách ảnh hưởng khi điều chuyển bao phủ lịch tương lai, lượt khám, chỉ định, kết quả và khoản chờ xử lý; mỗi ngoại lệ có chủ trách nhiệm.
- [ ] Gộp hồ sơ giữ mã cũ, mã sử dụng tiếp và liên kết lịch hẹn–lượt khám–chỉ định; không mở thêm quyền đọc nội dung sau gộp.
- [ ] Hủy dịch vụ đã thu tiền giữ thu gốc, tách người duyệt hủy/hoàn và đối chiếu nghĩa vụ với tiền thực nhận từng bên; gửi lặp không tạo hoàn trùng.
- [ ] Điều chỉnh kết quả có người lập/người duyệt đúng quyền, phiên bản, lý do và trạng thái giao nhận; bản nháp không thay thế bản đã phát hành.
- [ ] Bàn giao và ủy nhiệm lưu người thực hiện thực tế, căn cứ, phạm vi và thời hạn; không dùng chung tài khoản hoặc thay tác giả cũ.
- [ ] Bộ kiểm chứng dùng dữ liệu giả lập; thông báo lỗi, nhật ký và hồ sơ đối soát chỉ hiển thị dữ liệu cần thiết đúng quyền.

## Tài liệu tham khảo

Các nguồn HL7 dưới đây được đối chiếu theo **FHIR R4 v4.0.1** để tham khảo mô hình và thuật ngữ, không phải yêu cầu cơ sở bắt buộc triển khai FHIR hoặc quy định pháp lý Việt Nam. Các quy tắc duyệt, năng lực, hoàn tiền và thời gian trong bài là giả định thiết kế đã nêu; không suy ra điều kiện hành nghề, chẩn đoán, điều trị hoặc quyền lợi bảo hiểm từ các resource.

1. [HL7 FHIR R4 — PractitionerRole](https://hl7.org/fhir/R4/practitionerrole.html) — Tra cứu cách mô tả người thực hành gắn với tổ chức, vai trò, địa điểm, dịch vụ và khoảng thời gian; hỗ trợ tách nhân sự khỏi từng phân công phục vụ.
2. [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html) — Tra cứu lịch khả dụng của người/dịch vụ/địa điểm và kiểm tra nhiều lịch nguồn lực; phân biệt khả dụng với lịch hẹn thực tế.
3. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html) — Tra cứu ranh giới giữa mô hình trao đổi dữ liệu với hệ thống xác thực, kiểm soát truy cập và nhật ký; tránh coi phân công nghiệp vụ là chính sách quyền hoàn chỉnh.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html) — Tra cứu cách ghi hoạt động tạo/sửa một phiên bản và các tác nhân liên quan; hỗ trợ thiết kế truy nguyên khi bàn giao hoặc điều chỉnh bản ghi.
