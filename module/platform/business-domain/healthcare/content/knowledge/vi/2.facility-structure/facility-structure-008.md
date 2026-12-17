# Định danh đơn vị nội bộ và cơ sở đối tác gửi mẫu

> **Trọng tâm bài học:** Tách định danh của pháp nhân, cơ sở, đơn vị nội bộ và cơ sở đối tác để truy được nguồn gửi, bên nhận và trách nhiệm của từng giao dịch. **Nguyên tắc cốt lõi:** Khóa liên kết phải ổn định, quan hệ và quyền có phạm vi hiệu lực; đổi tên, bàn giao hoặc gộp hồ sơ không được xóa lịch sử hay tự mở rộng quyền.

## Mục tiêu học tập

- Phân biệt pháp nhân, cơ sở hoạt động, đơn vị nội bộ, địa điểm và đối tác gửi mẫu.
- Thiết kế định danh ổn định dù tên, địa chỉ hoặc cơ cấu tổ chức thay đổi.
- Gắn đúng vai trò đơn vị vào hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, bản ghi mẫu và kết quả.
- Theo dõi bàn giao trách nhiệm bằng dữ liệu sự kiện, không suy diễn từ vị trí hiện tại.
- Kiểm chứng quyền theo giao dịch và phân bổ viện phí theo từng bên bằng dữ liệu giả lập.

## Bài toán nghiệp vụ và giới hạn

Một yêu cầu dịch vụ có thể đi qua nhiều bên: nơi tạo chỉ định, đơn vị chịu trách nhiệm phục vụ, điểm tiếp nhận, cơ sở đối tác gửi mẫu, đơn vị thực hiện và nơi được phép nhận kết quả. Nếu tất cả được ghi trong một ô “khoa/phòng” hoặc “đối tác”, hệ thống khó trả lời ai chịu trách nhiệm ở từng bước, ai được đọc dữ liệu và khoản thu thuộc bên nào.

Bài học này tập trung vào mô hình định danh, quan hệ giữa các bên và luồng bàn giao trách nhiệm trong vận hành y tế. Không mô tả cách lấy, bảo quản, vận chuyển về mặt kỹ thuật, xử lý hoặc phân tích mẫu; không đưa hướng dẫn chẩn đoán, chỉ định chuyên môn hay điều trị. Các tên, mã, thỏa thuận, mức phí và quyền lợi dưới đây hoàn toàn giả lập để kiểm chứng thiết kế nghiệp vụ, không phải quy định thực tế.

## 1. Tách các đối tượng trước khi đặt mã

### 1.1. Không dùng một danh mục cho mọi loại “đơn vị”

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ giả lập | Điều không được suy ra |
|---|---|---|---|
| Pháp nhân | Chủ thể được ghi nhận trong quan hệ hợp đồng và tài chính | Công ty Y tế Sao Mộc Giả Lập | Một pháp nhân chỉ có một địa điểm |
| Cơ sở hoạt động | Một cơ sở thuộc pháp nhân, có phạm vi phục vụ xác định | Cơ sở Sao Mộc Đông | Tên cơ sở là định danh duy nhất |
| Đơn vị nội bộ | Bộ phận thuộc cơ cấu quản lý của cơ sở hoặc tổ chức | Bộ phận tiếp nhận, đơn vị thực hiện dịch vụ | Đơn vị luôn tương ứng một phòng vật lý |
| Địa điểm | Nơi hoạt động hoặc điểm phục vụ cụ thể | Quầy B, phòng 204, cổng tiếp nhận | Người làm ở cùng phòng có cùng quyền dữ liệu |
| Đối tác | Tổ chức bên ngoài có quan hệ nghiệp vụ với cơ sở | Đối tác Y tế Bờ Lau Giả Lập | Mọi chi nhánh của đối tác dùng chung quyền và công nợ |
| Cơ sở gửi mẫu của đối tác | Điểm hoạt động cụ thể được phép gửi theo quan hệ đã xác lập | Điểm Bờ Lau Tây | Được gửi mẫu đồng nghĩa được xem toàn bộ hồ sơ người bệnh |

Cơ sở hoạt động và cơ sở đối tác đều có thể có nhiều địa chỉ hoặc điểm bàn giao trong thời gian tồn tại. Cần xác định mức nào có định danh độc lập dựa vào trách nhiệm thực tế: nơi nào ký kết, nơi nào gửi, nơi nào được cấp quyền, nơi nào được đối soát công nợ.

Ví dụ, một đối tác có hai điểm gửi mẫu dùng cùng pháp nhân thanh toán nhưng mỗi điểm chỉ được nhận kết quả do chính điểm đó gửi. Khi đó phải tách ít nhất ba định danh: một định danh tổ chức đối tác và hai định danh cơ sở gửi. Không thể chỉ tạo một tài khoản “Bờ Lau” rồi cho thấy mọi giao dịch.

### 1.2. Tách cây quản lý và quan hệ hợp tác

Cây tổ chức thể hiện quan hệ trực thuộc, không thể hiện mọi luồng dịch vụ. Một cơ sở đối tác không trở thành đơn vị nội bộ chỉ vì thường xuyên gửi mẫu. Tương tự, một đơn vị nội bộ có thể phục vụ nhiều cơ sở nếu mô hình vận hành cho phép, dù chỉ có một đơn vị chủ quản.

```mermaid
flowchart LR
  LE["Pháp nhân Sao Mộc Giả Lập"] -->|quản lý| FAC["Cơ sở Sao Mộc Đông: FAC-SM-D"]
  FAC -->|quản lý| TN["Tiếp nhận: UNIT-TN"]
  FAC -->|quản lý| TH["Thực hiện dịch vụ: UNIT-TH"]
  PART["Đối tác Bờ Lau Giả Lập: PART-BL"] -->|cơ sở gửi| T["Điểm Tây: PFAC-BL-T"]
  PART -->|cơ sở gửi| N["Điểm Nam: PFAC-BL-N"]
  T -.->|REL-101 có thời hạn| TH
  N -.->|REL-102 có thời hạn| TH
```

Các mã trong sơ đồ chỉ là nhãn minh họa, không phải mã chính thức của bất kỳ hệ thống y tế nào. Nếu một đơn vị phục vụ chéo cơ sở, lưu phạm vi phục vụ bằng quan hệ có thời hạn, không tạo nhiều bản ghi trùng để ép vừa cây tổ chức. Mũi tên cây đọc là “bên trái quản lý/chứa bên phải”; nét đứt là quan hệ hợp tác, không phải quan hệ trực thuộc.

Để đối chiếu mô hình tích hợp, HL7 phân biệt cấu trúc tổ chức với địa điểm trong [FHIR R4 Organization](https://hl7.org/fhir/R4/organization.html) và mô tả quan hệ không phân cấp giữa các tổ chức bằng [OrganizationAffiliation](https://hl7.org/fhir/R4/organizationaffiliation.html). Đây là nguồn tham khảo thiết kế, không phải khẳng định mọi hệ thống phải dùng nguyên cấu trúc FHIR.

## 2. Nguyên tắc định danh ổn định

### 2.1. Khóa nội bộ, mã hiển thị và mã bên ngoài

Một bản ghi nên có ba lớp thông tin khác nhau:

1. **Khóa nội bộ bất biến**: do hệ thống cấp, dùng để liên kết giao dịch. Không đổi khi đổi tên, chuyển địa điểm hoặc đổi mã hiển thị.
2. **Mã nghiệp vụ hiển thị**: ngắn, dễ đọc, có quy tắc duy nhất trong phạm vi xác định. Đổi mã phải giữ lịch sử và bí danh để tra cứu.
3. **Định danh bên ngoài**: mã mà đối tác hoặc hệ thống khác sử dụng, luôn kèm nguồn cấp và loại mã. Không giả định duy nhất trên toàn hệ thống.

Tên và địa chỉ hỗ trợ tìm kiếm, không phải khóa. Tên có thể trùng, viết tắt, thay đổi hoặc chứa dấu khác nhau. Không nhúng quá nhiều thông tin vào khóa như tên khoa, quận, tầng và người phụ trách, vì những thông tin này đều có thể thay đổi.

Ví dụ hai hệ thống đối tác đều gửi `A01`. Hai giá trị đó chỉ trùng văn bản, không chắc cùng một cơ sở. Khóa ánh xạ cần có ngữ cảnh:

```text
Nguồn tích hợp = INT-BL
Loại đối tượng = partner_facility
Mã bên ngoài = A01
Thời gian áp dụng = [2027-01-01T00:00:00+07:00, không giới hạn)
Định danh nội bộ được ánh xạ = PFAC-BL-T
```

Không chọn đối tượng có tên “gần giống nhất” khi ánh xạ không rõ. Đưa giao dịch vào hàng chờ xác minh, ghi nguyên mã nguồn và người xử lý. Việc treo xác minh phải được hiển thị cho vận hành, tránh để yêu cầu mất khỏi danh sách công việc.

### 2.2. Thời gian hiệu lực là một phần của mô hình

Dùng khoảng hiệu lực có quy ước rõ, chẳng hạn bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc. Múi giờ phải được xác định khi trao đổi giữa các hệ thống.

- Đơn vị đang hoạt động được chọn cho giao dịch mới nếu vai trò tương ứng được cho phép.
- Đơn vị ngừng nhận mới không được chọn cho chỉ định mới, nhưng có thể còn trách nhiệm hoàn tất các giao dịch đang mở.
- Đơn vị ngừng hoạt động vẫn xuất hiện trong lịch sử và báo cáo.
- Thay đổi tên không tự viết lại tên đã chốt trên chứng từ hoặc phiên bản kết quả cũ.

Cần lưu cả định danh liên kết và thông tin tại thời điểm phát sinh khi nghiệp vụ cần tái hiện lịch sử, ví dụ tên cơ sở trên chứng từ đã phát hành. Chế độ xem hiện tại có thể hiển thị tên mới kèm tên cũ, nhưng không âm thầm sửa chứng từ cũ.

## 3. Mô hình dữ liệu nghiệp vụ đề xuất

Bảng sau là mô hình khái niệm để thảo luận yêu cầu, không bắt buộc tên bảng hoặc cách triển khai kỹ thuật.

| Nhóm dữ liệu | Thuộc tính quan trọng | Quy tắc cần xác nhận |
|---|---|---|
| Tổ chức/pháp nhân | `organization_id`, tên, loại, trạng thái | Tên không đủ để kết luận hai bản ghi là một |
| Cơ sở | `facility_id`, `organization_id`, tên, địa chỉ, thời hạn | Một cơ sở có chủ thể quản lý rõ ở từng thời điểm |
| Đơn vị nội bộ | `unit_id`, đơn vị chủ quản, đơn vị cấp trên, loại, thời hạn | Không tạo vòng trong cây trực thuộc |
| Phạm vi phục vụ | `unit_id`, `facility_id`, nhóm dịch vụ, thời hạn | Quyền nhận việc khác quyền xem hồ sơ |
| Cơ sở đối tác | `partner_facility_id`, `partner_organization_id`, địa chỉ, trạng thái | Các điểm gửi phải phân biệt được trong giao dịch và quyền truy cập |
| Quan hệ hợp tác | `relationship_id`, bên gửi, bên nhận, phạm vi dịch vụ, phiên bản thỏa thuận, thời hạn | Có đối tác trong danh mục chưa có nghĩa được gửi mọi dịch vụ |
| Ánh xạ định danh | nguồn cấp, loại đối tượng, mã nguồn, định danh nội bộ, thời hạn | Không có hai ánh xạ cùng hiệu lực cho cùng một khóa nguồn |
| Quyền đại diện | người/tài khoản, cơ sở được đại diện, hành động, phạm vi dữ liệu, thời hạn | Tài khoản tích hợp không tự có quyền như người dùng quản trị |
| Sự kiện bàn giao | đối tượng, bên giao, bên nhận, thời gian, trạng thái, chứng cứ, người xác nhận | Trạng thái gửi đi không đồng nghĩa bên nhận đã tiếp nhận |
| Trách nhiệm thanh toán | dòng dịch vụ, bên chịu, số tiền, căn cứ, phiên bản, trạng thái | Bên gửi mẫu không mặc nhiên là bên chịu phí |

Một cơ sở có thể vừa là nơi khám, nơi gửi và nơi nhận kết quả, nhưng đây là **nhiều vai trò của cùng định danh**, không phải lý do bỏ các trường vai trò. Mỗi vai trò có thể có thời hạn và quyền riêng.

### 3.1. Quy tắc duy nhất nên viết cụ thể

“Không trùng mã cơ sở” chưa đủ để kiểm thử. Cần làm rõ:

- Mã nội bộ duy nhất trong toàn hệ thống hay chỉ trong một pháp nhân?
- Khoảng trắng đầu/cuối và chữ hoa/chữ thường được chuẩn hóa thế nào?
- Mã hết hiệu lực có được cấp lại không? Thiết kế ưu tiên không cấp lại để tránh đọc nhầm lịch sử.
- Khi mã ngoài thay đổi, giữ lại ánh xạ cũ để đọc giao dịch cũ hay chỉ để tìm kiếm?
- Hai phiên bản ánh xạ có được giáp ranh nhưng không chồng lấn hiệu lực không?

Nếu chọn mã hiển thị duy nhất trong một pháp nhân, khóa tra cứu phải có `organization_id` đi kèm. Không đưa mã hiển thị trần vào API rồi để bên nhận đoán pháp nhân.

## 4. Gắn đơn vị vào đúng đối tượng vận hành

| Đối tượng | Nội dung nó đại diện | Quan hệ đơn vị/cơ sở cần giữ |
|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin người bệnh theo phạm vi quản lý được xác định | Nơi tạo hồ sơ, nguồn dữ liệu, định danh tại đối tác nếu có; không thay cho nơi phục vụ của mọi giao dịch |
| Lịch hẹn | Cam kết hoặc kế hoạch phục vụ vào thời gian xác định | Cơ sở phục vụ, đơn vị/nguồn lực được đặt, nơi tạo lịch; lịch hủy vẫn có lịch sử |
| Lượt khám | Một lần tiếp nhận/phục vụ thực tế, theo mô hình vận hành của cơ sở | Cơ sở tiếp nhận, đơn vị quản lý lượt và các lần chuyển đơn vị |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong bối cảnh đã ghi nhận | Nơi tạo chỉ định, bên gửi, đơn vị thực hiện dự kiến, bên nhận kết quả được phép |
| Bản ghi mẫu | Đối tượng theo dõi nhận diện và bàn giao mẫu cho yêu cầu liên quan | Mã mẫu theo nguồn, định danh nội bộ, cơ sở gửi, điểm nhận, bên đang chịu trách nhiệm |
| Kết quả | Dữ liệu đầu ra của dịch vụ, có phiên bản và trạng thái phát hành | Đơn vị tạo/phê duyệt theo phân quyền, phiên bản, người nhận được phép, lịch sử gửi |
| Dòng viện phí | Nghĩa vụ tài chính phát sinh từ dịch vụ | Đơn vị hạch toán, bên thu, bên chịu, giá áp dụng, khoản đã thu và điều chỉnh |

Không dùng `facility_id` trong hồ sơ người bệnh làm mặc định tuyệt đối cho tất cả lịch hẹn, lượt khám và chỉ định sau này. Người bệnh có thể có lịch tại cơ sở khác hoặc có dịch vụ do đối tác gửi. Thay đổi cơ sở phục vụ của một lịch không được chuyển toàn bộ lịch sử người bệnh sang cơ sở đó.

Một yêu cầu từ đối tác cũng không nhất thiết tạo ra một lượt khám trực tiếp của người bệnh tại bên nhận. Cần xác định loại giao dịch “dịch vụ do đối tác gửi” thay vì tạo một lượt khám giả chỉ để thỏa mãn trường bắt buộc. Nếu hệ thống cần một hồ sơ tiếp nhận dịch vụ, phải mô tả rõ nó khác lượt khám trực tiếp như thế nào.

Quan hệ giữa chỉ định, mẫu và kết quả không nên bị mặc định một-một cho mọi dịch vụ. Có thể mô hình hóa bảng liên kết để chỉ thể hiện những liên hệ thực tế đã được ghi nhận. Bài học không quyết định cấu trúc chuyên môn của từng loại dịch vụ.

## 5. Theo dõi bàn giao trách nhiệm bằng sự kiện

### 5.1. Những câu hỏi dữ liệu phải trả lời

Với một đối tượng đang được xử lý, hệ thống cần trả lời được:

- Được gửi trong quan hệ hợp tác nào và từ cơ sở nào?
- Ai ghi nhận việc gửi, ai xác nhận nhận và vào thời điểm nào?
- Đơn vị nào đang chịu trách nhiệm xử lý về mặt vận hành?
- Có chênh lệch giữa danh sách gửi và danh sách đã nhận không?
- Kết quả được phát hành cho ai, bằng kênh nào, theo phiên bản nào?

Chuỗi sự kiện ghi nhận trách nhiệm và dữ liệu nhận diện. Nó không phải hướng dẫn thao tác mẫu. Các điều kiện chuyên môn nếu có được viện dẫn bằng mã quy định do bên có thẩm quyền quản lý, không do BA tự đặt.

### 5.2. Ví dụ chuỗi sự kiện giả lập

Yêu cầu `REQ-701` do `PFAC-BL-T` gửi đến `FAC-SM-D`, tham chiếu chỉ định `ORD-701` và bản ghi mẫu `SPC-701`. Các bên dưới đây là vai trò trong hệ thống, không phải đơn vị giao vận cụ thể.

| Sự kiện | Bên giao → bên nhận | Dữ liệu vận hành cần ghi | Ý nghĩa trạng thái |
|---|---|---|---|
| Tạo yêu cầu | Tài khoản được ủy quyền của `PFAC-BL-T` → bên nhận | Mã yêu cầu nguồn, cơ sở gửi, quan hệ hợp tác, dịch vụ, liên kết người bệnh theo phạm vi được phép | Đã gửi yêu cầu dữ liệu, chưa xác nhận đã nhận đối tượng bàn giao |
| Đề nghị bàn giao | `PFAC-BL-T` → điểm tiếp nhận | Danh sách định danh, thời điểm, mã tham chiếu bàn giao | Chờ bên nhận đối chiếu và xác nhận |
| Xác nhận tiếp nhận | Điểm tiếp nhận → `UNIT-TN` | Định danh khớp, người xác nhận, thời điểm thực tế, sai lệch nếu có | Bên nhận đã xác nhận phạm vi trách nhiệm cụ thể |
| Chuyển trách nhiệm nội bộ | `UNIT-TN` → `UNIT-TH` | Đối tượng liên quan, người giao/nhận, trạng thái xác nhận | Chuyển trách nhiệm phải có dấu vết, không chỉ đổi ô đơn vị |
| Phát hành kết quả | Đơn vị có thẩm quyền → người nhận được phép | Mã kết quả, phiên bản, phạm vi nhận, thời điểm phát hành | Được phép cung cấp phiên bản đó cho đúng người nhận |
| Xác nhận nhận dữ liệu | Kênh nhận của `PFAC-BL-T` → hệ thống | Mã thông điệp, phiên bản, thời điểm xác nhận | Đã nhận dữ liệu, không đồng nghĩa đã xem hoặc đã có quyết định chuyên môn |

Thời điểm sự kiện thực tế và thời điểm nhập hệ thống có thể khác nhau. Lưu riêng cả hai khi cần, kèm lý do nhập muộn. Không cho nhập lại lịch sử mà mất người sửa hoặc giả như dữ liệu được ghi ngay tại thời điểm thực tế.

### 5.3. Sai lệch và gửi lặp

Nếu danh sách gửi có `SPC-701` nhưng bên nhận chưa xác nhận được định danh, trạng thái phải phản ánh “chờ đối chiếu”, không tự chuyển “đã nhận”. Sai lệch được gắn vào đúng bản ghi và có người chịu trách nhiệm xử lý.

Khi một thông điệp được gửi lại do mất kết nối, cặp `nguồn gửi + mã yêu cầu nguồn` hoặc khóa chống xử lý lặp đã thống nhất phải giúp nhận biết yêu cầu cũ. Khóa chống lặp khác mã mẫu và khác định danh người bệnh. Nếu nội dung của cùng một khóa nguồn thay đổi, xử lý như xung đột hoặc yêu cầu điều chỉnh có phiên bản, không âm thầm ghi đè.

## 6. Vòng đời danh mục và thay đổi cơ cấu

### 6.1. Mở mới một cơ sở đối tác

Hồ sơ mở mới cần thể hiện:

1. Tổ chức đối tác và cơ sở gửi cụ thể; không chỉ tên người liên hệ.
2. Dịch vụ được phép gửi, nơi nhận và thời hạn quan hệ.
3. Cách ánh xạ mã nguồn; quy tắc khi gặp mã lạ hoặc trùng.
4. Tài khoản đại diện, phạm vi được đọc/gửi/sửa và ngày hết quyền.
5. Người nhận kết quả theo từng loại quan hệ, cách xác nhận nhận dữ liệu và xử lý lỗi gửi.
6. Bảng giá/thỏa thuận tài chính áp dụng, bên chịu từng khoản và đầu mối đối soát.
7. Người phê duyệt mở mới, thời điểm và chứng cứ phê duyệt theo cơ chế nội bộ.

Việc kiểm chứng giấy tờ, quy định áp dụng và thẩm quyền chuyên môn phải do đơn vị có trách nhiệm xác nhận. Bài học chỉ yêu cầu hệ thống lưu căn cứ và trạng thái, không coi một bản ghi danh mục là bằng chứng đủ điều kiện hoạt động.

### 6.2. Đổi tên, tách, gộp và đóng

| Tình huống | Cách xử lý định danh | Ảnh hưởng phải được quyết định |
|---|---|---|
| Đổi tên nhưng cùng thực thể | Giữ khóa nội bộ, thêm phiên bản tên và thời hạn | Chứng từ cũ, tra cứu bằng tên cũ, tên hiển thị trên báo cáo |
| Chuyển vị trí | Giữ hay tạo mới tùy thực thể và phạm vi trách nhiệm đã xác minh | Địa điểm nhận, lịch hẹn tương lai, đầu mối bàn giao |
| Tách một đơn vị thành hai | Tạo định danh cho đơn vị mới, ghi quan hệ kế thừa | Giao dịch đang mở do ai xử lý; không tự chia lịch sử |
| Hai bản ghi thực sự trùng | Xác minh, chọn bản ghi chuẩn, lưu ánh xạ về bản chuẩn | Liên kết giao dịch, quyền, công nợ, mã nguồn và khả năng hoàn tác |
| Hai đơn vị hợp nhất về tổ chức | Ghi quyết định có hiệu lực và quan hệ kế thừa | Không coi đây là lỗi nhập trùng; lịch sử vẫn thuộc đơn vị cũ |
| Chấm dứt quan hệ đối tác | Đóng khả năng gửi mới theo thời hạn | Giao dịch còn mở, trả kết quả, xử lý phiên bản điều chỉnh và đối soát còn tồn |

Không dùng xóa cứng để xử lý một đơn vị từng phát sinh giao dịch. Đóng khả năng nhận mới và quyền truy cập là hai việc riêng: quyền xử lý tồn đọng phải được cấp hẹp, có thời hạn và phê duyệt, không mặc nhiên giữ toàn bộ quyền cũ.

### 6.3. Không nhầm gộp đơn vị với gộp hồ sơ người bệnh

Hai bản ghi cơ sở trùng có thể khiến dữ liệu bị phân tán theo đối tác. Hai hồ sơ người bệnh trùng có thể khiến một người có nhiều mã. Đây là hai bài toán khác nhau, cần người phê duyệt và bằng chứng khác nhau.

Gộp đơn vị không đồng nghĩa gộp các người bệnh thuộc hai đơn vị đó. Gộp hồ sơ người bệnh không cho phép mở rộng quyền của một đối tác sang các giao dịch tại cơ sở khác. Mọi liên kết sau gộp vẫn phải kiểm tra quyền theo nguồn, quan hệ và phạm vi giao dịch.

## 7. Phân quyền theo hành động và phạm vi

Không chỉ hỏi “vai trò này có vào được màn hình không”. Cần xác định cả hành động, cơ sở được đại diện, đối tượng được thao tác và trạng thái cho phép.

| Vai trò giả lập | Được làm trong phạm vi giao dịch được phân công | Không được mặc định cho phép |
|---|---|---|
| Quản trị danh mục | Tạo phiên bản thông tin đơn vị, thiết lập ánh xạ theo phê duyệt | Xem toàn bộ dữ liệu người bệnh hoặc sửa kết quả |
| Tiếp nhận nội bộ | Xem dữ liệu cần đối chiếu, xác nhận nhận, ghi sai lệch | Phê duyệt gộp hồ sơ hoặc cấp quyền rộng cho đối tác |
| Điều phối nội bộ | Chuyển trách nhiệm giữa các đơn vị phù hợp | Thay nội dung kết quả đã phát hành |
| Người có thẩm quyền kết quả | Phát hành hoặc điều chỉnh kết quả trong phạm vi được giao | Bỏ qua lưu vết hoặc sửa số tiền đã thu |
| Người dùng `PFAC-BL-T` | Gửi yêu cầu của điểm Tây và xem phiên bản được phát hành cho điểm Tây | Xem giao dịch điểm Nam hoặc toàn bộ lịch sử người bệnh |
| Đầu mối tài chính đối tác | Xem dòng đối soát và chứng từ cần thiết theo thỏa thuận | Xem chi tiết kết quả chỉ vì chịu phí |
| Tài khoản tích hợp | Gửi/nhận loại thông điệp đã cấp quyền | Tự chọn mọi `partner_facility_id` trong nội dung gửi |

Định danh cơ sở trong yêu cầu phải được đối chiếu với cơ sở mà tài khoản được đại diện. Không tin giá trị trong payload chỉ vì thông điệp đến từ kết nối hợp lệ. Nếu tài khoản điểm Tây gửi `partner_facility_id = PFAC-BL-N`, từ chối hoặc đưa vào quy trình xác minh đã thống nhất; không “sửa hộ” thành điểm Tây mà không lưu lý do.

FHIR không tự cung cấp một cơ chế bảo mật hoàn chỉnh; bên triển khai vẫn phải có xác thực, quyết định quyền truy cập và nhật ký kiểm tra theo [FHIR R4 Security](https://hl7.org/fhir/R4/security.html). Vì vậy, các quyền trong bảng trên là chính sách nghiệp vụ giả lập cần được phê duyệt, không phải quyền tự sinh từ một mã cơ sở.

Nhật ký truy cập nên đủ xác định người/tài khoản, cơ sở đại diện, hành động, đối tượng, thời điểm và kết quả cho phép/từ chối. Không sao chép toàn bộ nội dung hồ sơ hoặc kết quả vào log vận hành nếu không cần cho mục đích kiểm soát. Màn hình tài chính chỉ lấy dữ liệu cần đối soát, không tái sử dụng nguyên màn hình hồ sơ chuyên môn.

## 8. Tách bên gửi, bên thực hiện và bên chịu viện phí

Một dòng dịch vụ có thể có các vai trò độc lập:

- **Bên gửi**: cơ sở tạo hoặc chuyển yêu cầu.
- **Bên thực hiện**: đơn vị chịu trách nhiệm thực hiện dịch vụ được giao.
- **Bên phát hành chứng từ và bên thu**: được xác định theo mô hình tài chính đã phê duyệt.
- **Bên chịu phí**: người bệnh, tổ chức bảo hiểm, đối tác hoặc nguồn khác theo căn cứ của giao dịch.
- **Bên nhận kết quả**: đối tượng được phép nhận dữ liệu, không suy ra từ bên trả tiền.

Cần xác nhận giá ở thời điểm nào, phiên bản thỏa thuận nào và cách xử lý thay đổi giá. Không lấy giá hiện tại của đối tác để tính lại giao dịch đã chốt trong quá khứ.

### 8.1. Ví dụ phân bổ một dịch vụ

Dòng `CHG-701` có giá giả lập 600.000 đồng. Thỏa thuận thử nghiệm phân bổ như sau:

| Bên chịu | Số tiền | Trạng thái tại thời điểm kiểm thử |
|---|---:|---|
| Người bệnh | 200.000 đồng | Đã thu đủ |
| Tổ chức bảo hiểm giả lập | 300.000 đồng | Mới gửi yêu cầu quyền lợi, chưa xác nhận, chưa thu |
| Đối tác Bờ Lau Giả Lập | 100.000 đồng | Đã nhận khoản trả trước được phân bổ cho dòng dịch vụ |
| **Tổng** | **600.000 đồng** | Tổng phân bổ bằng giá dòng dịch vụ |

Các giá trị trên là dữ kiện của bài tập, không phải tỷ lệ bảo hiểm thực tế. Quyền lợi dự kiến không được trình bày như số tiền chắc chắn đã được bảo hiểm chấp nhận. Nếu bị từ chối, hệ thống cần quy tắc xử lý phần thiếu có căn cứ; không tự dồn cho người bệnh hoặc đối tác.

### 8.2. Hủy dịch vụ đã có khoản thu

Giả sử `ORD-701` chưa thực hiện, chưa phát hành kết quả, được duyệt hủy toàn bộ và không có phí hủy trong thỏa thuận giả lập. Khi đó:

1. Ghi người duyệt, lý do, thời điểm, dòng dịch vụ và các khoản chịu phí bị ảnh hưởng.
2. Điều chỉnh giảm nghĩa vụ 600.000 đồng bằng bút toán/chứng từ liên kết với dòng gốc theo cơ chế của hệ thống; không xóa dòng đã thu.
3. Khoản người bệnh đã trả 200.000 đồng trở thành khoản cần hoàn. Chỉ ghi “đã hoàn” khi có xác nhận hoàn thực tế.
4. Khoản đối tác đã trả 100.000 đồng trở thành khoản cần đối soát. Trong dữ kiện này, dự kiến hoàn về số dư trả trước của đối tác, chỉ hoàn tất khi được ghi nhận theo thỏa thuận.
5. Yêu cầu bảo hiểm 300.000 đồng phải được rút hoặc điều chỉnh theo kênh tương ứng và theo dõi phản hồi. Không ghi “hoàn bảo hiểm 300.000 đồng” vì chưa thu khoản đó.
6. Trạng thái chỉ định, phí và hoàn tiền được theo dõi riêng. Chỉ định đã hủy không chứng minh mọi nghĩa vụ tài chính đã giải quyết.

Phân bổ giảm: 200.000 + 300.000 + 100.000 = 600.000 đồng. Tiền đã nhận cần xử lý: 200.000 + 100.000 = 300.000 đồng. Phân biệt hai tổng này giúp tránh yêu cầu hoàn vượt số tiền thực thu.

## 9. Điều chỉnh kết quả và giữ đúng nguồn gốc

Kết quả đã phát hành phải có định danh và phiên bản. Việc sửa tên cơ sở trong danh mục khác với điều chỉnh một kết quả đã phát hành. Không cho thay nội dung kết quả bằng cách cập nhật trực tiếp bản cũ mà không lưu dấu vết.

Ví dụ `RES-701/v1` đã phát hành cho `PFAC-BL-T`. Một người có thẩm quyền phát hành `RES-701/v2` do cần điều chỉnh thông tin hành chính đã xác minh. Thiết kế cần lưu:

- Liên kết `v2` thay thế `v1`, lý do, người tạo, người phê duyệt và thời điểm phát hành.
- Dữ liệu trước/sau cần thiết để kiểm tra thay đổi, trong phạm vi quyền truy cập.
- Cơ sở gửi, đơn vị thực hiện và danh sách người nhận đúng theo giao dịch gốc, trừ khi có quyết định thay đổi hợp lệ được ghi nhận riêng.
- Lịch sử gửi `v1`, thông báo có phiên bản thay thế, lịch sử gửi `v2` và xác nhận nhận từng phiên bản.
- Trạng thái của `v1` là đã được thay thế, không biến mất khỏi lịch sử được cấp quyền.

Có thể đối chiếu cách gắn hoạt động tạo/sửa với một phiên bản bản ghi, tác nhân và nguồn dữ liệu trong [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html). Mô hình lưu phiên bản và xác nhận gửi/nhận trong bài là yêu cầu thiết kế của tình huống, không phải tên trạng thái bắt buộc của FHIR.

Nếu lỗi là gắn nhầm cơ sở gửi, cần quy trình xử lý sự cố dữ liệu và xác minh người nhận, không chỉ đổi `partner_facility_id` rồi gửi lại hàng loạt. Việc có thể thu hồi dữ liệu đã gửi hay không phụ thuộc kênh nhận; không hiển thị “đã thu hồi” khi mới gửi yêu cầu thu hồi. Không gửi phiên bản mới tới mọi chi nhánh của đối tác để bù cho việc chưa xác định đúng người nhận.

## 10. Điều kiện nghiệm thu nghiệp vụ trọng yếu

Những điều kiện dưới đây giúp xác định thiết kế đã giải quyết đúng bài toán định danh, không chỉ có một màn hình danh mục:

| Điều kiện đầu vào | Hành động | Kết quả cần quan sát |
|---|---|---|
| Hai nguồn đều dùng mã `A01` | Nhận yêu cầu từ từng nguồn | Ánh xạ theo nguồn, loại và thời hạn; không chọn nhầm cơ sở |
| Cùng một nguồn có hai ánh xạ `A01` chồng lấn hiệu lực | Kích hoạt ánh xạ thứ hai | Chặn trạng thái mơ hồ và báo rõ xung đột |
| Cơ sở đổi tên | Mở giao dịch cũ và tạo giao dịch mới | Liên kết vẫn đúng; dữ liệu đã chốt giữ được ngữ cảnh lịch sử |
| Quan hệ đối tác hết hiệu lực | Gửi yêu cầu mới | Không tự nhận như quan hệ đang hoạt động; giao dịch cũ xử lý theo quyền tồn đọng đã duyệt |
| Tài khoản điểm Tây khai điểm Nam trong nội dung | Gửi yêu cầu | Không tạo được giao dịch vượt phạm vi đại diện; có dấu vết từ chối/xác minh |
| Yêu cầu cùng khóa nguồn được gửi lặp | Nhận lại cùng nội dung | Không nhân đôi chỉ định hoặc khoản phí |
| Cùng khóa nguồn nhưng nội dung thay đổi | Nhận thông điệp lần sau | Không ghi đè im lặng; đưa vào luồng xung đột/điều chỉnh |
| Bên gửi khai đã bàn giao nhưng bên nhận chưa xác nhận | Mở lịch sử trách nhiệm | Hiển thị đang chờ xác nhận; không khẳng định đã nhận |
| Gộp hồ sơ người bệnh | Tra cứu bằng tài khoản đối tác hạn chế | Không lộ giao dịch của cơ sở khác |
| Kết quả có phiên bản mới | Tra cứu và gửi lại | Hiển thị phiên bản hiện hành cùng dấu vết phiên bản cũ; theo dõi nhận độc lập |
| Dịch vụ hủy nhưng hoàn tiền đang chờ | Xem màn hình đối soát | Không báo hoàn tiền xong chỉ vì chỉ định đã hủy |

Bên cạnh kiểm thử giao diện, cần kiểm chứng qua kênh tích hợp và báo cáo. Một màn hình lọc đúng cơ sở không đủ nếu API cho tải toàn bộ kết quả hoặc báo cáo xuất file bỏ qua cùng quy tắc quyền.

## 11. Chỉ số vận hành và cách hiểu

- **Tỷ lệ yêu cầu không ánh xạ được cơ sở gửi**: số yêu cầu chưa ánh xạ được chia tổng yêu cầu nhận trong cùng kỳ, có quy tắc loại gửi lặp. Chỉ số này phát hiện vấn đề danh mục hoặc tích hợp, không đánh giá chất lượng chuyên môn.
- **Số bàn giao chờ xác nhận**: đếm theo định danh bàn giao/đối tượng và trạng thái, không cộng mọi thông điệp gửi lại.
- **Tuổi tồn đọng bàn giao**: chênh lệch từ thời điểm đề nghị bàn giao đến thời điểm kiểm tra đối với các trường hợp chưa được xác nhận. Ngưỡng cảnh báo là thỏa thuận vận hành, không suy ra thời gian phù hợp về chuyên môn.
- **Tỷ lệ gửi kết quả có xác nhận nhận**: tính theo cặp kết quả–phiên bản–người nhận được yêu cầu trong kỳ; nêu rõ kết quả chưa cần xác nhận có thuộc mẫu số không.
- **Khoản thu chưa xử lý sau hủy**: phần tiền thực thu còn chờ hoàn hoặc chuyển số dư. Không gộp với nghĩa vụ bảo hiểm chưa được thu.
- **Số lần truy cập vượt phạm vi bị chặn**: phân tích theo tài khoản và cơ sở đại diện để phát hiện cấu hình sai hoặc hành vi bất thường; không xem nhiều lần bị chặn là bằng chứng duy nhất của vi phạm.

Báo cáo phải ghi rõ dùng cây tổ chức hiện tại hay cấu trúc tại thời điểm giao dịch. Nếu cơ sở đổi tên hoặc đơn vị được hợp nhất, hai cách nhìn có thể cho nhóm tổng khác nhau nhưng không được làm mất khả năng đối chiếu về giao dịch gốc.

## Sản phẩm mẫu — Hồ sơ giao dịch đối tác từ yêu cầu đến xác nhận nhận kết quả

### Bối cảnh và dữ kiện đầu vào

Đây là ca CS độc lập với các ca hủy/điều chỉnh ở các mục trước và bài thực hành. Ngày 18/06/2027, tài khoản `ACC-T` đại diện duy nhất `PFAC-BL-T` gửi yêu cầu nguồn `REQ-CS1` qua `INT-BL`, khai mã cơ sở `A01`, dịch vụ phi mô tả `SV-01` trong quan hệ `REL-101` còn hiệu lực. Người bệnh giả lập có mã nội bộ `PAT-CS1` đã được xác minh liên kết trong phạm vi cho phép. Không có lịch hẹn hoặc lượt khám trực tiếp tại bên nhận trong ca này; hệ thống chỉ tạo hồ sơ tiếp nhận dịch vụ đối tác, không tạo lượt khám giả. Đơn vị đích là `UNIT-TH` tại `FAC-SM-D`.

Giả định đã có phê duyệt nghiệp vụ để ghi nhận các sự kiện và phát hành một bản ghi kết quả chỉ chứa dữ liệu hành chính thử nghiệm. Nhật ký giả lập cùng ngày, múi giờ `+07:00`: `U-TN-CS` xác nhận sự kiện `EV-CS1` lúc 08:30; `U-TH-CS` xác nhận nhận trách nhiệm ở `EV-CS2` lúc 08:35; người có thẩm quyền `U-PH-CS` phát hành bản ghi hành chính lúc 11:00; hệ thống ghi gửi lúc 11:01 và xác nhận nhận lúc 11:02. Đây là dữ kiện để đối chiếu bản ghi, không phải lịch thao tác chuyên môn. Sản phẩm dưới đây không chứa thao tác mẫu hay nội dung y khoa.

### Bộ quy tắc quyết định hoàn chỉnh

Áp dụng theo thứ tự; dừng tại điều kiện chặn đầu tiên. Khi gửi lại, kiểm tra quyền hiện hành trước khi trả thông tin của giao dịch cũ.

| Thứ tự | Điều kiện | Quyết định và bản ghi phải có |
|---|---|---|
| 1 | Tài khoản chưa được xác thực hoặc không có quyền gửi loại yêu cầu này | Từ chối; ghi tài khoản, phạm vi yêu cầu và lý do theo chính sách nhật ký; không tạo chỉ định |
| 2 | Mã `INT-BL / partner_facility / A01` không có đúng một ánh xạ tại thời điểm áp dụng | Chờ xác minh; giữ mã nguồn, thông điệp và người xử lý, không đoán bằng tên |
| 3 | Cơ sở sau ánh xạ ngoài quyền đại diện, hoặc quan hệ/dịch vụ hết phạm vi hay hết hiệu lực | Chặn xử lý; ghi căn cứ và đầu mối xác minh, không tạo giao dịch mới hay trả dữ liệu cũ vượt quyền |
| 4 | Cùng khóa `INT-BL + REQ-CS1`, cùng nội dung đã tiếp nhận | Trả tham chiếu giao dịch cũ trong phạm vi quyền; ghi lần truyền mới, không tạo phí/chỉ định mới |
| 5 | Cùng khóa nguồn nhưng nội dung thay đổi | Ghi xung đột, giữ hai nội dung theo quyền; chờ xác minh hoặc yêu cầu điều chỉnh, không ghi đè |
| 6 | Đạt quyền, ánh xạ, quan hệ và chưa xử lý lần nào | Tạo `ORD-CS1`, liên kết `PAT-CS1`, `PFAC-BL-T`, `REL-101`, `UNIT-TH` và hồ sơ tiếp nhận dịch vụ |
| 7 | Có xác nhận bàn giao trách nhiệm hợp lệ trong hệ thống | Ghi sự kiện bên giao/bên nhận, người xác nhận, đối tượng và thời điểm; cập nhật phần trách nhiệm đã xác nhận |
| 8 | Có bản ghi kết quả được phê duyệt phát hành | Lưu `RES-CS1/v1` gắn `ORD-CS1`, cơ sở gửi và người nhận `PFAC-BL-T`; ghi lần gửi và trạng thái xác nhận độc lập |

Các điều kiện chuyên môn cần thiết nếu có nằm ngoài phạm vi ca CS; bảng không trao thẩm quyền thực hiện hoặc phát hành chỉ vì dữ liệu định danh hợp lệ.

### Đầu ra cuối ca được nghiệm thu

| Bản ghi | Nội dung cuối ca cần quan sát |
|---|---|
| Ánh xạ sử dụng | `INT-BL / partner_facility / A01 → PFAC-BL-T`, ghi nhận phiên bản/hiệu lực đã dùng |
| Chỉ định và ngữ cảnh | `ORD-CS1`, nguồn `REQ-CS1`, `PAT-CS1`, loại dịch vụ đối tác; lịch hẹn và lượt khám trực tiếp đều không phát sinh |
| Phạm vi trách nhiệm | Sự kiện `EV-CS1`: điểm tiếp nhận xác nhận về `UNIT-TN`; `EV-CS2`: `UNIT-TN → UNIT-TH` đã được bên nhận xác nhận; mỗi sự kiện có người, thời điểm, phạm vi và tham chiếu chứng cứ giả lập |
| Kết quả hành chính thử | `RES-CS1/v1`, đã phê duyệt/phát hành, thuộc `ORD-CS1`, đơn vị phát hành theo quyền; không chứa dữ liệu chuyên môn |
| Lần truyền/nhận | `MSG-CS1`: gửi `v1` cho điểm Tây; `ACK-CS1`: xác nhận cùng thông điệp và phiên bản; kết thúc chờ nhận khi đã có xác nhận hợp lệ |
| Quyền và tài chính | `ACC-T` được đọc giao dịch này trong quyền đã cấp; tài khoản điểm Nam bị chặn. Bên chịu phí nếu có được tham chiếu từ thỏa thuận riêng, không suy ra bằng cơ sở gửi và không cấp quyền đọc kết quả vì trả phí |

### Tiêu chí Given–When–Then và nhánh ngoại lệ

1. **Given** đúng quyền/ánh xạ/quan hệ, **When** tiếp nhận `REQ-CS1`, **Then** chỉ một `ORD-CS1` mang đúng cơ sở gửi và đơn vị đích được tạo, không sinh lượt khám trực tiếp.
2. **Given** đã có `ORD-CS1`, **When** nhận lại cùng khóa và nội dung, **Then** trả cùng định danh, chỉ tăng lịch sử truyền, không tăng số chỉ định/khoản phí.
3. **Given** đã đề nghị bàn giao nhưng chưa có xác nhận của bên nhận, **When** tra lịch sử, **Then** hiển thị chờ xác nhận; không tự kết luận bên nhận đã chịu trách nhiệm.
4. **Given** `RES-CS1/v1` được phát hành, **When** chưa nhận `ACK-CS1`, **Then** phát hành là đã xong nhưng nhận dữ liệu vẫn đang chờ; chỉ xác nhận khớp mới đóng bước này.
5. **Given** tài khoản điểm Nam, **When** gọi API hoặc xuất báo cáo về `ORD-CS1`, **Then** bị chặn như trên giao diện, không lộ bản ghi trong danh sách.
6. **Given** ca độc lập có mã cơ sở không ánh xạ được hoặc cùng khóa nguồn với nội dung khác, **When** nhận thông điệp, **Then** tạo công việc xác minh/xung đột có người phụ trách; giữ thông điệp gốc và không tạo giao dịch “tạm đoán”.

### Vì sao chọn thiết kế này?

- **Định danh nguồn và cơ sở là hai khóa khác nhau:** Giúp xử lý gửi lại mà không nhầm mã yêu cầu với mã cơ sở, đồng thời truy ngược về nguồn nếu đổi tên danh mục.
- **Quan hệ hợp tác tách cây tổ chức:** `REL-101` xác định phạm vi có thời hạn; đối tác không thừa hưởng vai trò nội bộ của `UNIT-TH`.
- **Sự kiện, phát hành và xác nhận nhận tách riêng:** Xác định được công việc còn chờ ai; một lần gửi thất bại không làm mất bản đã phát hành hoặc tạo kết quả mới.
- **Quyền bám giao dịch thay vì chỉ bám người bệnh:** Tránh lộ giao dịch điểm Nam sau gộp người bệnh và tránh cấp quyền kết quả từ vai trò trả tiền.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng tên đối tác làm khóa liên kết | Tên trùng/đổi cách viết khiến giao dịch sang sai thực thể | Sai: nối bằng “Bờ Lau”; đúng: khóa bất biến + ánh xạ có nguồn và hiệu lực, tên chỉ dùng tra cứu |
| Gộp mọi chi nhánh vào một mã | Không tách được trách nhiệm gửi, người nhận kết quả hoặc công nợ theo điểm | Giữ `PART-BL` cho tổ chức, `PFAC-BL-T` và `PFAC-BL-N` cho hai cơ sở; kiểm thử quyền chéo bằng hai tài khoản |
| Ép đối tác vào cây đơn vị nội bộ | Quan hệ quản lý sai dẫn tới thừa hưởng quyền nội bộ | Dùng quan hệ hợp tác có thời hạn như `REL-101`; không đặt điểm Tây làm con của `UNIT-TH` |
| Chỉ lưu “đơn vị hiện tại” | Mất bên giao/nhận và không biết bước nào chưa xác nhận | Ghi từng sự kiện kèm đối tượng, hai bên, người xác nhận và thời điểm; tách “đề nghị” với “đã nhận” |
| Cho người trả phí xem kết quả | Đồng nhất trách nhiệm tài chính với quyền dữ liệu, gây lộ thông tin | Tài khoản tài chính chỉ nhận trường đối soát cần thiết; quyền kết quả được cấp riêng theo giao dịch |
| Đổi danh mục rồi viết lại lịch sử | Không còn tên/cơ cấu đã dùng trên giao dịch hoặc chứng từ cũ | Giữ định danh và phiên bản hiệu lực; dùng thông tin đã chốt cho bản cũ, tên mới cho chế độ xem hiện tại có chú thích |
| Gộp người bệnh rồi mở mọi giao dịch | Quyền bám người bệnh chuẩn thay vì nguồn và quan hệ của từng giao dịch | Sau `PAT-B2 → PAT-B1`, giữ nguồn của `ORD-B2` là điểm Nam và tiếp tục chặn `ACC-T` |
| Coi hủy chỉ định là hoàn tiền xong | Chưa phân biệt nghĩa vụ, tiền thực thu và phản hồi bảo hiểm | Giảm nghĩa vụ 600.000 đồng nhưng chỉ xử lý 300.000 đồng thực thu trong ca C; chờ xác nhận từng khoản |
| Ghi đè kết quả đã phát hành | Mất bản người nhận đã giữ, không điều tra được nội dung thay đổi | Tạo `v2` liên kết `v1`, lưu lý do/phê duyệt và nhật ký gửi/nhận từng phiên bản |
| Tạo yêu cầu mới mỗi lần lỗi kết nối | Gửi lặp tạo trùng chỉ định, phí hoặc thông báo | Nhận diện bằng khóa nguồn; cùng nội dung dùng giao dịch cũ, khác nội dung mở xung đột có lưu vết |

## Bài thực hành

Các ca sau độc lập, dùng định danh và số liệu giả lập. Không cộng các ca thành một tình huống tài chính hoặc lịch sử người bệnh duy nhất.

### Danh mục dùng chung

| Mã | Loại | Dữ kiện |
|---|---|---|
| `FAC-SM-D` | Cơ sở nội bộ | Cơ sở Sao Mộc Đông Giả Lập |
| `UNIT-TN` | Đơn vị nội bộ | Tiếp nhận tại `FAC-SM-D` |
| `UNIT-TH` | Đơn vị nội bộ | Thực hiện dịch vụ tại `FAC-SM-D` |
| `PART-BL` | Đối tác | Bờ Lau Giả Lập |
| `PFAC-BL-T` | Cơ sở đối tác | Điểm Tây; ánh xạ `INT-BL/A01` |
| `PFAC-BL-N` | Cơ sở đối tác | Điểm Nam; ánh xạ `INT-BL/A02` |
| `REL-101` | Quan hệ hợp tác | Điểm Tây gửi dịch vụ giả lập `SV-01` đến `UNIT-TH`; hiệu lực toàn bộ tháng 6/2027 |
| `ACC-T` | Tài khoản đối tác | Chỉ được đại diện điểm Tây và nhận kết quả được phát hành cho điểm Tây |

Cả hai điểm đối tác có cùng pháp nhân thanh toán trong ví dụ, nhưng không có quyền đọc giao dịch chéo. Mã dịch vụ `SV-01` không mô tả kỹ thuật hoặc tác dụng y khoa.

### Bài 1 — Phân loại và ánh xạ định danh cơ bản

**Dữ kiện:** `UNIT-TN` thuộc `FAC-SM-D`; quầy B là địa điểm phục vụ của đơn vị đó. Nguồn `INT-BL` dùng `A01` cho `PFAC-BL-T` từ 01/06/2027; nguồn độc lập `INT-KM` dùng cùng chuỗi `A01` cho một cơ sở khác `PFAC-KM-1` trong cùng tháng.

**Đầu ra:** Lập bảng phân loại ba đối tượng `UNIT-TN`, quầy B, `PFAC-BL-T`; viết hai dòng ánh xạ mã ngoài gồm nguồn, loại, mã, đích và hiệu lực. Nêu điều kiện duy nhất ngăn ánh xạ mơ hồ mà vẫn cho phép hai nguồn cùng dùng `A01`.

### Bài 2 — Ca A: đặt trùng lịch tại hai mã đơn vị

**Dữ kiện:** nguồn lực phục vụ `RES-ROOM-01` được hai đơn vị hiển thị cùng sử dụng tại `FAC-SM-D`. Sức chứa là một lịch trong cùng thời gian. Lịch `APT-A1` đã xác nhận ngày 15/06/2027 từ 09:00 đến 09:20, múi giờ `+07:00`, cho người bệnh giả lập `PAT-A1`. Nhân viên thử đặt `APT-A2` từ 09:10 đến 09:30 qua mã đơn vị còn lại, cho `PAT-A2`. Chỉ kiểm chứng xung đột nguồn lực, không kiểm chứng nội dung chuyên môn.

**Đầu ra:** Viết ba tiêu chí nghiệm thu cho xung đột thường, thời điểm giáp ranh và xác nhận đồng thời, kèm mã nguồn lực gây xung đột. **Câu hỏi cần xử lý:** Hệ thống có được nhận cả hai lịch vì mã đơn vị khác nhau không? Cần khóa và thông báo theo thực thể nào? Nếu hai yêu cầu xác nhận đến đồng thời, kiểm tra nào phải còn đúng tại bước lưu cuối cùng?

### Bài 3 — Ca B: gộp hồ sơ người bệnh trùng nhưng không gộp quyền

**Dữ kiện:** `PAT-B1` được tạo từ điểm Tây và có giao dịch `ORD-B1`. `PAT-B2` được tạo từ điểm Nam và có `ORD-B2`. Đầu mối có thẩm quyền đã xác minh bằng dữ kiện giả lập rằng hai hồ sơ là cùng một người; không dùng chỉ tên hoặc số điện thoại làm căn cứ duy nhất. Bản chuẩn được chọn là `PAT-B1`. Tài khoản `ACC-T` vẫn chỉ được đại diện điểm Tây.

**Đầu ra:** Lập bảng liên kết trước/sau gộp và ma trận quyền của `ACC-T` trên hai chỉ định, kèm tối thiểu bốn trường nhật ký gộp. **Câu hỏi cần xử lý:** Cần giữ những định danh nào sau gộp? `ACC-T` có được thấy `ORD-B2` vì hồ sơ người bệnh đã gộp không? Cách nào giúp điều tra hoặc hoàn tác thao tác gộp sai mà không mất liên kết nguồn?

### Bài 4 — Ca C: hủy dịch vụ đã thu một phần theo các bên

**Dữ kiện:** dùng duy nhất dòng `CHG-701` ở mục 8 với tổng 600.000 đồng, đã nhận 200.000 đồng từ người bệnh và 100.000 đồng từ đối tác; 300.000 đồng bảo hiểm mới ở trạng thái yêu cầu. Được duyệt hủy toàn bộ trước thực hiện, không có phí hủy. Kênh hoàn tiền người bệnh chưa trả xác nhận; hệ thống đối soát đối tác chưa ghi tăng số dư.

**Đầu ra:** Lập bảng ba bên gồm nghĩa vụ giảm, tiền đã thu, thao tác cần xử lý và trạng thái còn chờ; chứng minh tổng giảm và tổng tiền thực thu khác nhau. **Câu hỏi cần xử lý:** Số tiền cần giảm nghĩa vụ, số tiền đã thu cần xử lý và trạng thái hiển thị cho từng bên là gì? Có được đánh dấu mọi việc “hoàn tất” ngay sau khi duyệt hủy chỉ định không?

### Bài 5 — Ca D: điều chỉnh kết quả có lưu vết

**Dữ kiện:** `RES-D1/v1` thuộc `ORD-D1`, cơ sở gửi là `PFAC-BL-T`, đơn vị thực hiện `UNIT-TH`. `v1` đã phát hành và được điểm Tây xác nhận nhận. Người có thẩm quyền duyệt điều chỉnh một thông tin hành chính và phát hành `v2`. Lần gửi `v2` đầu tiên chưa có xác nhận nhận từ điểm Tây.

**Đầu ra:** Thiết kế bảng phiên bản, bảng lần gửi/nhận và bốn tiêu chí nghiệm thu bao phủ quyền, thay thế bản cũ, thiếu xác nhận và gửi lại; không đưa nội dung chuyên môn vào bản ghi thử. **Câu hỏi cần xử lý:** Cần giữ gì của `v1`? Trạng thái phát hành và trạng thái nhận `v2` có giống nhau không? `ACC-T` và người dùng điểm Nam được thấy gì? Làm sao gửi lại `v2` mà không tạo một kết quả mới không liên quan?

## Câu hỏi tự kiểm tra

1. Vì sao một đơn vị nội bộ có thể chuyển phòng nhưng vẫn giữ định danh đơn vị? Đơn vị và địa điểm khác nhau ở trách nhiệm nào?
2. Chuỗi `A01` có đủ để nhận diện cơ sở trên nhiều nguồn không? Cần thêm ngữ cảnh nào?
3. Bên gửi khai “đã bàn giao” có đủ để chuyển trạng thái bên nhận thành “đã tiếp nhận” không? Vì sao?
4. Tổ chức đối tác trả toàn bộ phí có mặc nhiên được xem kết quả hay toàn bộ hồ sơ người bệnh không?
5. Quan hệ hợp tác hết hạn có đồng nghĩa xóa toàn bộ quyền xử lý kết quả cũ không? Phạm vi tồn đọng cần được quản lý thế nào?
6. Điều gì dễ sai nếu chỉ dùng một trạng thái “hoàn tất” cho chỉ định, thanh toán, phát hành và nhận kết quả?

## Đáp án gợi ý

<details>
<summary>Đáp án 5 bài thực hành</summary>

### Bài 1

`UNIT-TN` là đơn vị nội bộ; quầy B là địa điểm; `PFAC-BL-T` là cơ sở đối tác, không phải con trong cây nội bộ. Hai ánh xạ là `INT-BL / partner_facility / A01 → PFAC-BL-T` và `INT-KM / partner_facility / A01 → PFAC-KM-1`, đều có hiệu lực từ `2027-06-01T00:00:00+07:00` đến trước `2027-07-01T00:00:00+07:00` trong bài tập. Khóa kiểm tra gồm nguồn–loại–mã đã chuẩn hóa và khoảng hiệu lực không chồng lấn; hai nguồn khác nhau không xung đột vì `A01` không có tính duy nhất toàn cục.

### Bài 2 — Ca A

Không nhận cả hai lịch đã xác nhận vì chúng cùng chiếm `RES-ROOM-01` trong khoảng thời gian chồng lấn. Mã đơn vị hiển thị khác nhau không tạo thêm sức chứa. Kiểm tra dựa vào định danh nguồn lực dùng chung, cơ sở, khoảng thời gian và các trạng thái thực sự chiếm chỗ. Khi có hai thao tác đồng thời, quy tắc không chồng lấn phải được bảo đảm tại thời điểm xác nhận/lưu, không chỉ trên màn hình tra cứu trống trước đó. Theo quy ước khoảng thời gian kết thúc không bao gồm, một lịch bắt đầu đúng 09:20 có thể không trùng `APT-A1`, nếu không có khoảng đệm nào khác đã được cấu hình.

Tiêu chí gợi ý: (1) Với `APT-A1` đang xác nhận, khi đặt `APT-A2` thì từ chối kèm `RES-ROOM-01`; (2) với lịch mới bắt đầu 09:20 và không có đệm, khi xác nhận thì không báo trùng với `APT-A1`; (3) khi hai lịch chồng lấn cùng xác nhận, chỉ tối đa một lịch được lưu ở trạng thái chiếm chỗ. Quy tắc cuối phải được kiểm tra nhất quán khi lưu để không bị hai giao dịch vượt qua cùng lúc.

### Bài 3 — Ca B

Giữ dấu vết `PAT-B2` được hợp nhất về `PAT-B1`, nguồn tạo hồ sơ, định danh người bệnh do mỗi đối tác cấp và các liên kết giao dịch trước/sau thao tác. `ORD-B2` vẫn có cơ sở gửi điểm Nam. `ACC-T` không được mở `ORD-B2` chỉ nhờ có cùng người bệnh chuẩn. Nhật ký gộp cần người duyệt, căn cứ tham chiếu, thời điểm và danh sách liên kết đã thay đổi. Nếu hỗ trợ tách lại, phải xem xét các giao dịch phát sinh sau gộp trước khi hoàn tác; không dùng nút “undo” làm mất dữ liệu mới.

| Đối tượng | Trước gộp | Sau gộp | `ACC-T` được mở? |
|---|---|---|---|
| `ORD-B1` | `PAT-B1`, điểm Tây | Người bệnh chuẩn `PAT-B1`, nguồn điểm Tây giữ nguyên | Có, trong quyền đã cấp |
| `ORD-B2` | `PAT-B2`, điểm Nam | Người bệnh chuẩn `PAT-B1`, nguồn điểm Nam giữ nguyên, còn tham chiếu mã cũ | Không |

Nhật ký tối thiểu gồm mã gộp, bản ghi nguồn/đích, người duyệt, căn cứ tham chiếu, thời điểm và danh sách liên kết thay đổi. Giữ nguồn giao dịch giúp kiểm chứng vì sao việc thống nhất người bệnh không thống nhất quyền giữa các cơ sở.

### Bài 4 — Ca C

Giảm nghĩa vụ 600.000 đồng. Chờ hoàn người bệnh 200.000 đồng; chờ điều chỉnh về số dư đối tác 100.000 đồng theo dữ kiện; rút/điều chỉnh yêu cầu bảo hiểm 300.000 đồng và theo dõi phản hồi. Tổng tiền thực thu cần xử lý là 300.000 đồng, không phải 600.000 đồng. Chưa có xác nhận hoàn hoặc đối soát thì vẫn là đang xử lý. Hủy chỉ định, giảm phí, hoàn tiền và phản hồi bảo hiểm là các trạng thái khác nhau.

| Bên | Giảm nghĩa vụ | Đã thu | Xử lý | Trạng thái lúc kiểm tra |
|---|---:|---:|---|---|
| Người bệnh | 200.000 | 200.000 | Hoàn tiền theo khoản thu gốc | Chờ xác nhận hoàn |
| Đối tác | 100.000 | 100.000 | Trả về số dư theo thỏa thuận | Chờ ghi tăng số dư |
| Bảo hiểm giả lập | 300.000 | 0 | Rút/điều chỉnh yêu cầu | Chờ phản hồi, không có tiền bảo hiểm để hoàn |
| **Tổng (đồng)** | **600.000** | **300.000** | Không xóa dòng gốc | Chưa hoàn tất đối soát |

### Bài 5 — Ca D

Giữ `v1` và lịch sử đã gửi/nhận, đánh dấu có phiên bản thay thế. `v2` có thể ở trạng thái đã phát hành nhưng đang chờ xác nhận nhận. `ACC-T` chỉ truy cập phiên bản đã được phát hành cho điểm Tây trong giao dịch của điểm Tây; điểm Nam không có quyền mặc định. Gửi lại cùng định danh kết quả và cùng phiên bản `v2`, có mã thông điệp/lần gửi riêng để theo dõi, không tạo `v3` nếu nội dung không thay đổi. Cơ chế chống lặp tại bên nhận phải phân biệt phiên bản kết quả với số lần truyền dữ liệu.

Sản phẩm gợi ý để kiểm thử:

| Kết quả | Phiên bản | Tình trạng bản ghi | Người nhận | Tình trạng nhận |
|---|---|---|---|---|
| `RES-D1` | `v1` | Được thay thế bởi `v2`, giữ lịch sử | `PFAC-BL-T` | Đã xác nhận từ trước |
| `RES-D1` | `v2` | Đã phát hành; tham chiếu bản trước và phê duyệt điều chỉnh | `PFAC-BL-T` | Chờ xác nhận |

Bảng lần gửi lưu cặp kết quả–phiên bản–người nhận, mã lần gửi, thời điểm, kết quả truyền và xác nhận nếu có. Bốn tiêu chí: (1) `ACC-T` mở được `v2` trong phạm vi điểm Tây, điểm Nam bị chặn; (2) mở lịch sử vẫn thấy `v1` và lý do thay thế; (3) phát hành `v2` không tự tạo xác nhận đã nhận; (4) gửi lại tạo lần gửi mới cho cùng `v2`, bên nhận không tạo thêm một bản kết quả độc lập. Các tiêu chí tách dữ liệu, quyền và truyền nhận để điều tra được từng sai lệch.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Tổ chức khác địa điểm.** Đơn vị là bên chịu trách nhiệm theo cơ cấu; địa điểm cho biết hoạt động ở đâu. Đổi phòng không nhất thiết tạo đơn vị mới, còn cùng phòng không làm hai vai trò có chung quyền.
2. **Không đủ.** `A01` cần đi kèm nguồn cấp, loại đối tượng và hiệu lực ánh xạ; thiếu ngữ cảnh có thể chọn nhầm một cơ sở khác dùng cùng mã.
3. **Không.** Dữ liệu gửi và dữ liệu xác nhận tiếp nhận là hai sự kiện; phải giữ trạng thái chờ cùng bên xử lý sai lệch để không nhận trách nhiệm thay bên chưa xác nhận.
4. **Không.** Vai trò trả tiền chỉ cho phép dữ liệu đối soát cần thiết theo quyền được cấp; quyền nhận kết quả cần căn cứ riêng trên đúng giao dịch.
5. **Ngừng gửi mới và xử lý tồn là hai phạm vi.** Khóa nhận giao dịch mới khi quan hệ hết hiệu lực; quyền sửa/nhận kết quả cũ nếu được duyệt phải hẹp, có thời hạn và vẫn có nhật ký, không duy trì toàn bộ quyền cũ.
6. **Không có một con số “hoàn tất” chung.** Gộp trạng thái dễ đánh dấu đã hoàn tiền khi mới hủy chỉ định, hoặc đã nhận khi mới phát hành. Tách trạng thái theo đối tượng rồi tổng hợp điều kiện đóng giúp truy nguyên việc nào còn chờ ai xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Mỗi pháp nhân, cơ sở, đơn vị, địa điểm và cơ sở đối tác trong mô hình được phân loại rõ; đối tác không nằm sai trong cây nội bộ.
- [ ] Khóa nội bộ không đổi khi đổi tên; giao dịch cũ tra lại được tên/căn cứ đã chốt tại thời điểm phát sinh.
- [ ] Ánh xạ có nguồn cấp, loại mã, mã nguồn và hiệu lực; kiểm thử chặn hai ánh xạ cùng khóa nguồn chồng lấn thời hạn.
- [ ] Kiểm thử `ACC-T` giả khai điểm Nam bị chặn cả ở giao diện, API và xuất báo cáo; nhật ký đủ truy người/tài khoản và đối tượng.
- [ ] Mỗi giao dịch phân biệt được hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả; không tạo lượt khám trực tiếp giả cho dịch vụ đối tác.
- [ ] Ca đặt chồng `RES-ROOM-01` bị chặn cả khi xác nhận đồng thời; thời điểm giáp ranh có kết quả theo quy ước khoảng thời gian.
- [ ] Ca gộp `PAT-B2 → PAT-B1` giữ nguồn/mã cũ và lịch sử liên kết; không mở `ORD-B2` cho tài khoản điểm Tây.
- [ ] Đề nghị bàn giao chưa có xác nhận không được hiển thị đã nhận; ghi riêng thời điểm thực tế và thời điểm nhập khi có chênh lệch.
- [ ] Gửi lặp cùng khóa và nội dung không tạo thêm chỉ định/phí; cùng khóa khác nội dung tạo xung đột, không ghi đè.
- [ ] Ca hủy phân biệt 600.000 đồng giảm nghĩa vụ với 300.000 đồng thực thu cần xử lý; không báo đã hoàn khi chưa có xác nhận.
- [ ] Kết quả điều chỉnh giữ `v1`, lý do và phê duyệt `v2`; gửi lại `v2` chỉ tạo lần truyền mới, không thêm phiên bản nội dung.
- [ ] Quan hệ hết hiệu lực chặn giao dịch mới; xử lý tồn đọng dùng quyền hẹp có phê duyệt, và bên trả phí không tự có quyền kết quả.

## Kết luận

Định danh đúng giúp mỗi giao dịch trả lời được năm câu hỏi: thực thể nào, đang đóng vai trò gì, hiệu lực tại thời điểm nào, được làm gì và chịu phần trách nhiệm nào. Cây tổ chức, quan hệ đối tác, lịch sử bàn giao, quyền dữ liệu và phân bổ viện phí phải liên kết được nhưng không được đồng nhất với nhau. Thiết kế tốt giữ được nguồn gốc của giao dịch khi đổi tên, gộp hồ sơ, hủy dịch vụ hoặc phát hành kết quả thay thế, mà không làm mất lịch sử hay mở rộng quyền ngoài phạm vi đã cho phép.

## Tài liệu tham khảo

Các tài liệu HL7 dưới đây được cố định ở FHIR R4 v4.0.1 để tra cứu nhất quán, không phải tuyên bố đây là phiên bản mới nhất hoặc yêu cầu pháp lý áp dụng tại Việt Nam. Các quy tắc nghiệp vụ và mức phí của bài là giả lập; nhóm dự án phải xác minh chính sách, thỏa thuận và quy định áp dụng trước triển khai.

1. [HL7 FHIR R4 — Organization](https://hl7.org/fhir/R4/organization.html)
   Tra cứu `identifier`, `alias`, `active`, `partOf` và ranh giới giữa cấu trúc tổ chức với địa điểm.
2. [HL7 FHIR R4 — OrganizationAffiliation](https://hl7.org/fhir/R4/organizationaffiliation.html)
   Tra cứu quan hệ giữa hai tổ chức riêng biệt, vai trò, thời hạn và phạm vi dịch vụ/địa điểm, thay vì ép đối tác vào cây trực thuộc.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html)
   Tra cứu cách gắn tác nhân, hoạt động tạo/sửa và nguồn dữ liệu với bản ghi hoặc phiên bản; phân biệt nguồn gốc thay đổi với nhật ký truy cập.
4. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html)
   Tra cứu ranh giới của chuẩn trao đổi dữ liệu và trách nhiệm triển khai xác thực, quyền truy cập, kiểm tra đầu vào và kiểm toán.
