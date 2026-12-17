# Chuyển liên kết lịch hẹn, lượt khám và chứng từ sang hồ sơ chính

> **Trọng tâm bài học:** chuyển đúng liên kết lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ từ hồ sơ trùng về hồ sơ chính mà vẫn tìm lại được nguồn phát sinh. **Nguyên tắc cốt lõi:** gộp định danh không phải gộp các sự kiện nghiệp vụ, sửa tài liệu đã ký, thay bên chịu viện phí hoặc cấp thêm quyền xem; chỉ hoàn tất khi tập mã, tiền và quyền truy cập đã được đối chiếu.

## Mục tiêu học tập

- Phân biệt liên kết người bệnh hiện hành với thông tin lịch sử trên tài liệu đã ký và chứng từ đã xác nhận.
- Lập danh mục chuyển theo quan hệ hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và viện phí; chọn cách chuyển cho từng loại đối tượng.
- Thiết kế bước phê duyệt, chốt phạm vi và xử lý thay đổi đồng thời khi lượt khám còn mở.
- Kiểm chứng tập mã trước/sau, khoản đã thu, khoản còn phải thu và trách nhiệm của từng bên chi trả bằng dữ liệu giả lập.
- Xử lý lịch chồng giờ, hủy dịch vụ đã thu tiền và điều chỉnh kết quả bằng các luồng riêng có lưu vết, đúng quyền.
- Viết tiêu chí nghiệm thu cho thử lại, đồng bộ một phần và truy cập hồ sơ sau gộp.

## 1. Bối cảnh và ranh giới nghiệp vụ

Sau khi hai hồ sơ được xác minh là của cùng một người, việc chọn hồ sơ chính chưa làm cho lịch hẹn, lượt khám và chứng từ tự động xuất hiện đúng chỗ. Bước tiếp theo là chuyển **liên kết chủ thể** của những đối tượng đủ điều kiện về hồ sơ chính, đồng thời giữ được lịch sử chúng đã được tạo, xử lý và ký dưới hồ sơ nào.

Bài học tập trung vào thiết kế nghiệp vụ cho bước chuyển liên kết trong cơ sở y tế: xác định đối tượng cần chuyển, giữ nguyên những quan hệ nào, xử lý dữ liệu đang thay đổi ra sao, kiểm chứng đầy đủ và phân quyền cho người thực hiện. Không bàn cách chẩn đoán, điều trị hoặc quyết định chuyên môn.

Trong bài:

- **Hồ sơ chính** là hồ sơ định danh người bệnh được chọn để tiếp tục sử dụng.
- **Hồ sơ nguồn** là hồ sơ trùng đã được xác minh, chuẩn bị ngừng sử dụng độc lập.
- **Chuyển liên kết** là đổi hoặc bổ sung quan hệ đến hồ sơ chính theo loại dữ liệu; không mặc nhiên sửa nội dung nghiệp vụ của đối tượng.
- **Đợt chuyển** là một yêu cầu có mã riêng, danh sách đối tượng, người phê duyệt, trạng thái và bằng chứng đối chiếu.

Mọi mã hồ sơ, thời điểm và số tiền dưới đây là dữ liệu giả lập. Các cơ chế phê duyệt, chữ ký và phân bổ viện phí là giả định thiết kế của tình huống, không phải quy định áp dụng chung cho mọi cơ sở hay hợp đồng bảo hiểm.

**Đích cần đạt:** từ hồ sơ chính, người có quyền tìm được đầy đủ lịch hẹn, lượt khám và chứng từ thuộc cùng người bệnh; không tạo thêm lượt khám, mất chứng từ, đổi người chịu tiền hoặc che khuất phiên bản kết quả trước đó.

## 2. Không đồng nhất những đối tượng khác nhau

Một hồ sơ định danh có thể có nhiều lịch hẹn và nhiều lượt khám. Một lịch hẹn không nhất thiết đã phát sinh lượt khám; một lượt khám có thể được tạo tại quầy mà không có lịch hẹn. Các chỉ định, kết quả và chứng từ lại có vòng đời riêng.

| Đối tượng | Nó đại diện cho điều gì? | Điều cần giữ khi chuyển liên kết |
|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin hành chính dùng để nhận diện người bệnh | Mã nguồn vẫn tra cứu được qua quan hệ hồ sơ trùng, không cấp cho người khác |
| Lịch hẹn | Cam kết dự kiến về thời gian, địa điểm, dịch vụ hoặc nguồn lực | Mã lịch, giờ hẹn, nguồn lực, trạng thái và lịch sử thay đổi |
| Lượt khám | Một lần tiếp nhận và xử lý nghiệp vụ thực tế tại cơ sở | Mã lượt, thời gian, đơn vị tiếp nhận và trạng thái đang xử lý hay đã kết thúc |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ gắn với lượt khám | Mã chỉ định, lượt khám, trạng thái thực hiện và quan hệ với khoản thu |
| Kết quả | Thông tin trả ra từ việc thực hiện một chỉ định | Chỉ định gốc, người lập/ký, thời điểm, phiên bản và lịch sử điều chỉnh |
| Chứng từ viện phí | Bảng kê, phiếu thu, phiếu hoàn hoặc bút toán điều chỉnh | Số chứng từ, giao dịch gốc, người nộp/nhận, số tiền và dấu vết xác nhận |
| Hồ sơ quyền lợi hoặc yêu cầu thanh toán | Căn cứ và tiến trình phân bổ phần chi trả giữa các bên | Hợp đồng/thẻ theo thời điểm phát sinh, bên trả tiền và trạng thái đối chiếu |

Ví dụ, chuyển hai lịch hẹn sang cùng một hồ sơ không có nghĩa là hai lịch đó trở thành một lịch. Chuyển hai lượt khám cũng không có nghĩa là gộp hai lần tiếp nhận thành một lần. Mã lượt khám là căn cứ để truy vết dịch vụ và viện phí; đổi mã này chỉ để “làm sạch” hồ sơ sẽ phá quan hệ nghiệp vụ.

Cần phân biệt thêm hai loại thông tin:

1. **Liên kết tra cứu hiện tại:** đối tượng được tìm thấy dưới hồ sơ chính nào.
2. **Thông tin tại thời điểm phát sinh:** hồ sơ, họ tên hiển thị, giấy tờ, người nộp tiền hoặc thông tin quyền lợi nào đã được ghi nhận khi lập/ký chứng từ.

Loại thứ nhất có thể được cập nhật theo chính sách chuyển liên kết. Loại thứ hai không được ghi đè âm thầm, đặc biệt khi đã là một phần của tài liệu được ký hoặc giao dịch đã xác nhận.

## 3. Xác định phạm vi chuyển theo đồ thị liên kết

Không nên chỉ tìm mọi dòng có `patient_id` bằng mã nguồn rồi đổi mã. Một đối tượng có thể liên kết đến người bệnh theo nhiều đường:

```mermaid
flowchart LR
    P["Hồ sơ người bệnh"] --> A["Lịch hẹn"]
    A -->|Có thể phát sinh| E["Lượt khám"]
    P -->|Tiếp nhận trực tiếp| E
    E --> O["Chỉ định"]
    O --> R["Kết quả và các phiên bản"]
    E --> B["Bảng kê"]
    B --> T["Phiếu thu, điều chỉnh, hoàn tiền"]
    E --> C["Hồ sơ quyền lợi"]
    C --> Q["Yêu cầu thanh toán và phản hồi"]
    P --> D["Chỉ mục tài liệu và tệp đính kèm"]
    D --> X["Liên kết hệ thống khác"]
```

Một lượt khám có thể có cả `patient_id` và `appointment_id`; chỉ định có thể chứa `encounter_id` và một mã người bệnh được sao chép phục vụ tra cứu. Chỉ sửa lượt khám mà bỏ mã tra cứu của chỉ định có thể làm kết quả biến mất khỏi màn hình hồ sơ chính. Ngược lại, chỉ sửa chỉ định mà để lượt khám thuộc hồ sơ nguồn tạo ra dữ liệu mâu thuẫn.

Danh mục chuyển phải xác định **đường sở hữu nghiệp vụ**, không chỉ tên cột:

| Nhóm dữ liệu | Cách xử lý liên kết được lựa chọn trong thiết kế minh họa | Không được suy diễn thành |
|---|---|---|
| Lịch hẹn chưa khóa sửa | Đổi liên kết người bệnh hiện hành; giữ mã lịch | Hủy lịch, đổi giờ hoặc hợp nhất lịch |
| Lượt khám và dữ liệu vận hành được phép cập nhật | Đổi chủ thể hiện hành; giữ mã lượt và các quan hệ con | Mở lại lượt đã kết thúc hoặc đổi ngày tiếp nhận |
| Chỉ định | Giữ `encounter_id`; đồng bộ liên kết người bệnh hiện hành nếu đối tượng có trường này | Đặt lại dịch vụ hoặc thay đổi trạng thái thực hiện |
| Kết quả và tài liệu đã ký | Giữ bản gốc; cập nhật chỉ mục truy cập hoặc ánh xạ sang hồ sơ chính theo thiết kế được duyệt | Sửa nội dung, thay người ký hoặc tạo phiên bản mới chỉ vì gộp hồ sơ |
| Phiếu thu, phiếu hoàn, bút toán đã xác nhận | Giữ giao dịch gốc; tạo quan hệ tra cứu đến hồ sơ chính và lưu nguồn phát sinh | Đổi người trả tiền, xóa khoản đã thu hoặc tự hoàn tiền |
| Yêu cầu đã gửi sang bên bảo hiểm/hệ thống ngoài | Giữ mã và thông điệp đã gửi; quản lý ánh xạ định danh và quy trình sửa riêng nếu cần | Gửi lại yêu cầu mới mà không kiểm soát trùng |
| Tệp đính kèm | Chuyển chỉ mục sau khi xác nhận đúng chủ thể; giữ mã tệp, phiên bản và quyền xem | Sao chép tệp sang nhiều hồ sơ hoặc mở rộng quyền truy cập |

Cơ sở có thể chọn cấu trúc dữ liệu khác, nhưng đặc tả phải nói rõ với từng loại: cập nhật quan hệ trực tiếp, bổ sung ánh xạ hay phải dừng chờ xử lý ngoại lệ. “Chuyển toàn bộ dữ liệu liên quan” là mô tả chưa đủ để triển khai và nghiệm thu.

## 4. Điều kiện trước khi bắt đầu

Đợt chuyển chỉ đi tiếp khi đã đáp ứng các điều kiện sau:

- Hồ sơ nguồn và hồ sơ chính đã được xác minh cùng người theo quy trình được phê duyệt. Tên, số điện thoại hoặc địa chỉ giống nhau không đủ để tự chuyển chứng từ.
- Có người chịu trách nhiệm phê duyệt và căn cứ chọn hồ sơ chính. Bài này nhận kết quả xác minh đó làm đầu vào, không thay thế bước xác minh.
- Cả hai hồ sơ không thuộc một đợt gộp đang xử lý khác; không tạo vòng ánh xạ hoặc để hồ sơ nguồn trỏ tới chính nó.
- Đã kiểm kê cả dữ liệu trực tiếp và dữ liệu con, kể cả hồ sơ đã đóng, tài liệu đã ký, giao dịch đã thu và dữ liệu đang chờ phản hồi từ hệ thống ngoài.
- Đã xác định khả năng xử lý dữ liệu đang phát sinh. Nếu hệ thống không bảo đảm được chuyển an toàn khi lượt khám đang mở, phải hoãn thao tác gộp và đưa ra cách tiếp tục phục vụ, thay vì khóa vô thời hạn.
- Các đối tượng chưa chứng minh được đúng chủ thể được đánh dấu ngoại lệ. Không chuyển một chứng từ chỉ vì nó đang nằm dưới mã nguồn nếu có bằng chứng nó thuộc người khác.
- Người phê duyệt nhìn thấy số lượng, ảnh hưởng và ngoại lệ cần thiết trong phạm vi quyền của mình, không mặc nhiên được đọc toàn bộ nội dung y tế.

### Ma trận trách nhiệm tối thiểu

| Vai trò | Có thể cần làm | Không tự có quyền làm chỉ vì được gộp hồ sơ |
|---|---|---|
| Tiếp nhận/quản trị dữ liệu định danh | Đối chiếu hồ sơ, lập danh sách chuyển, xử lý mã nguồn trở thành bí danh | Đọc mọi kết quả, sửa nội dung đã ký, hoàn tiền |
| Điều phối lịch | Giải quyết lịch bị chồng sau chuyển theo quyết định được ghi nhận | Xóa một lịch để cho đủ điều kiện hoàn tất đối chiếu |
| Nhân sự phụ trách lượt khám/tài liệu | Xác nhận liên kết và xử lý ngoại lệ thuộc phạm vi chuyên trách | Thay đổi dữ liệu chuyên môn ngoài thẩm quyền |
| Thu ngân/kế toán | Đối chiếu chứng từ, khoản phải thu, giao dịch điều chỉnh hoặc hoàn | Đổi quyền lợi hoặc người chịu tiền theo hồ sơ mới mà không có căn cứ |
| Bộ phận bảo hiểm/đối chiếu | Xác nhận quan hệ định danh và xử lý thông điệp liên quan bên chi trả | Dùng quyền lợi đang có để tính lại mọi dịch vụ quá khứ |
| Người phê duyệt gộp | Phê duyệt phạm vi và ngoại lệ theo chính sách cơ sở | Tự động cấp thêm quyền xem cho mọi người tham gia |

Một cơ sở có thể yêu cầu tách người lập và người duyệt. Đặc tả cần ghi rõ điều kiện nào phải có phê duyệt riêng, thay vì giả định mọi nhân viên tiếp nhận đều có quyền chuyển cả dữ liệu tài chính và tài liệu đã ký.

## 5. Sản phẩm mẫu: chuyển liên kết đầu-cuối cho hai hồ sơ cùng người

### 5.1. Dữ kiện đầu vào

Cơ sở giả lập đã xác minh `BN-G004` và `BN-G001` cùng là người bệnh có tên hiển thị “Người bệnh M”. Hồ sơ chính được chọn là `BN-G001`. Mã đợt chuyển là `MG-007`. Không có hồ sơ thứ ba trong phạm vi bài tập.

Trước khi chuyển, hồ sơ chính chỉ có một lịch hẹn và chưa có lượt khám, chỉ định, kết quả hoặc chứng từ viện phí. Hồ sơ nguồn có các đối tượng dưới đây.

**Lịch hẹn:**

| Mã lịch | Hồ sơ trước chuyển | Thời gian | Nguồn lực | Trạng thái và quan hệ |
|---|---|---|---|---|
| `LH-101` | `BN-G001` | 16/09/2026, 09:15–09:45 | `R-A` | Đã xác nhận; chưa có lượt khám |
| `LH-201` | `BN-G004` | 16/09/2026, 09:00–09:30 | `R-B` | Đã xác nhận; chưa có lượt khám |
| `LH-202` | `BN-G004` | 14/09/2026, 08:00–08:30 | `R-C` | Đã tiếp nhận, liên kết `LK-091` |

`R-A` và `R-B` là hai nguồn lực khác nhau. Cả hai lịch đều đã có chỗ trên nguồn lực của mình; xung đột cần phát hiện sau gộp là **một người có hai lịch chồng thời gian**, không phải hai người cùng chiếm một chỗ của nguồn lực.

**Lượt khám, chỉ định và kết quả thuộc hồ sơ nguồn:**

| Đối tượng | Dữ kiện nghiệp vụ |
|---|---|
| `LK-091` | Lượt ngày 14/09/2026, đang mở, phát sinh từ `LH-202` |
| `LK-092` | Lượt ngày 10/09/2026, đã kết thúc, tiếp nhận trực tiếp không có lịch hẹn |
| `CD-301` | Thuộc `LK-091`, đang chờ thực hiện; chưa ghi nhận vào bảng kê và chưa thu tiền |
| `CD-302` | Thuộc `LK-092`, đã hoàn thành; có kết quả `KQ-302` |
| `CD-303` | Thuộc `LK-091`, chưa thực hiện; đã thu 200.000 đồng; đang có yêu cầu hủy chờ duyệt |
| `KQ-302` | Phiên bản 1 đã ký, thuộc `CD-302`; chưa có yêu cầu điều chỉnh |

**Chứng từ và trách nhiệm chi trả thuộc hồ sơ nguồn:**

| Đối tượng | Nội dung giả lập |
|---|---|
| `BK-401` | Bảng kê đã xác nhận cho `CD-302`, tổng 1.000.000 đồng |
| `PT-402` | Phiếu thu đã xác nhận 300.000 đồng từ người bệnh, đối ứng `BK-401` |
| `BK-403` | Bảng kê đã xác nhận cho `CD-303`, tổng 200.000 đồng, người bệnh chịu toàn bộ |
| `PT-404` | Phiếu thu đã xác nhận 200.000 đồng từ người bệnh, đối ứng `BK-403` |
| `BH-501` | Yêu cầu chi trả cho `BK-401`, bên bảo hiểm đã chấp nhận 600.000 đồng trong tình huống giả lập, chưa chuyển tiền |
| Phần doanh nghiệp chi trả | Doanh nghiệp được xác nhận chịu 100.000 đồng của `BK-401`, chưa chuyển tiền |

Không có giao dịch hoàn tiền, khoản điều chỉnh hoặc kết quả thứ hai trong dữ kiện ban đầu. `CD-301` chưa vào bảng kê nên không được cộng vào số tiền đã ghi nhận dưới đây.

### 5.2. Ảnh chụp đối chiếu trước chuyển

Chỉ đếm mỗi đối tượng theo mã duy nhất. Không đếm một phiếu thu hai lần vì nó vừa xuất hiện trong màn hình lượt khám vừa xuất hiện trong màn hình viện phí.

| Chỉ tiêu | Hồ sơ chính trước | Hồ sơ nguồn trước | Hồ sơ chính dự kiến sau chuyển |
|---|---:|---:|---:|
| Lịch hẹn | 1 | 2 | 3 |
| Lượt khám | 0 | 2 | 2 |
| Chỉ định | 0 | 3 | 3 |
| Kết quả đã ký | 0 | 1 | 1 |
| Bảng kê đã xác nhận | 0 | 2 | 2 |
| Phiếu thu đã xác nhận | 0 | 2 | 2 |
| Yêu cầu chi trả bảo hiểm | 0 | 1 | 1 |

Đây là số lượng có thể **tra cứu từ hồ sơ chính**, không có nghĩa là hệ thống đã sửa nội dung bên trong mọi chứng từ đã ký.

Đối chiếu tài chính riêng, đơn vị đồng:

| Chỉ tiêu | Trước chuyển | Ngay sau chuyển, chưa xử lý yêu cầu hủy |
|---|---:|---:|
| Tổng giá trị hai bảng kê | 1.200.000 | 1.200.000 |
| Người bệnh chịu | 500.000 | 500.000 |
| Bảo hiểm chịu theo xác nhận giả lập | 600.000 | 600.000 |
| Doanh nghiệp chịu | 100.000 | 100.000 |
| Đã thu từ người bệnh | 500.000 | 500.000 |
| Còn phải thu từ bảo hiểm | 600.000 | 600.000 |
| Còn phải thu từ doanh nghiệp | 100.000 | 100.000 |
| Đã hoàn cho người bệnh | 0 | 0 |

Kiểm tra: `500.000 + 600.000 + 100.000 = 1.200.000`. Số đã thu 500.000 đồng và khoản phải thu 700.000 đồng là trạng thái thanh toán của cùng tổng giá trị này, không phải các khoản để cộng thêm vào doanh thu. Việc liên kết về hồ sơ chính không tạo ra thu tiền mới.

### 5.3. Bộ đầu ra hoàn chỉnh và quyết định thiết kế

Trong nhánh thành công, người lập có quyền lập `MG-007`, người duyệt có quyền chấp thuận phạm vi ở mục 5.1; kiểm tra phiên bản xác nhận chưa có phát sinh mới. Hệ thống thực hiện luồng ở mục 6, nhận đủ xác nhận đồng bộ, rồi người có quyền nghiệm thu bằng các tiêu chí tại mục 10. Mẫu biên bản sau đây là đầu ra nghiệp vụ của nhánh đó, không phải mẫu tài nguyên FHIR hay yêu cầu triển khai một cơ sở dữ liệu cụ thể.

| Hạng mục của biên bản `MG-007` | Kết quả phải ghi nhận |
|---|---|
| Quyết định định danh | `BN-G004 → BN-G001`; nguồn ngừng dùng độc lập, vẫn tra cứu được; gắn căn cứ xác minh, người lập và người duyệt từ nhật ký đợt |
| Tập lịch hẹn tra cứu được | `{LH-101, LH-201, LH-202}`; chỉ đổi chủ thể `LH-201`, `LH-202`, không tạo lại `LH-101` |
| Tập lượt khám và quan hệ lịch | `{LK-091, LK-092}`; giữ `LH-202 → LK-091`, `LK-092` tiếp nhận trực tiếp |
| Chỉ định và kết quả | `{CD-301, CD-302, CD-303}` giữ lượt/trạng thái; `KQ-302` phiên bản 1 vẫn thuộc `CD-302 → LK-092`; tra cứu qua chỉ mục, không sửa bản đã ký |
| Viện phí và bảo hiểm | `{BK-401, BK-403}`, `{PT-402, PT-404}`, `{BH-501}` giữ mã, đối ứng và số tiền; không gửi yêu cầu chi trả mới |
| Đối chiếu tiền | Giá trị 1.200.000 đồng; người bệnh chịu/đã nộp 500.000 đồng; bảo hiểm chịu/còn phải thu 600.000 đồng; doanh nghiệp chịu/còn phải thu 100.000 đồng; hoàn 0 đồng |
| Quyền và bằng chứng | Quyền trên từng đối tượng không mở rộng; có liên kết nhật ký trước/sau, xác nhận từng hệ thống và kết quả kiểm tra mã nguồn |
| Ngoại lệ không chặn theo giả định bài | Giao điều phối xử lý `LH-101` chồng `LH-201`; giữ yêu cầu hủy `CD-303` chờ duyệt, ghi rõ đầu mối và trạng thái, chưa hoàn tiền |
| Kết luận | Hoàn tất chuyển liên kết sau khi các kiểm tra bắt buộc đạt; hai đầu việc trên vẫn mở, không được ghi “đã xử lý hết” |

**Vì sao chọn thiết kế này:**

1. **Giữ mã sự kiện, chỉ đổi liên kết cần thiết:** lịch hẹn, lượt khám và chỉ định là những đối tượng khác nhau. Nhờ vậy `LK-092` không bị ghép vào `LK-091`, chứng từ vẫn truy về đúng dịch vụ.
2. **Tách tra cứu khỏi bản gốc đã xác nhận:** chỉ mục làm dữ liệu xuất hiện dưới hồ sơ chính mà không viết lại chữ ký, người nộp tiền hoặc phiên bản kết quả. Mã nguồn vẫn phục vụ kiểm toán và đối chiếu thông điệp cũ.
3. **Nghiệm thu theo cả tập mã và từng bên chịu tiền:** chỉ đếm số lượng có thể bỏ qua đối tượng bị thay nhầm; chỉ so tổng tiền có thể che việc dồn 600.000 đồng của bảo hiểm sang người bệnh.
4. **Tách hoàn tất liên kết khỏi công việc phát sinh:** lịch chồng và yêu cầu hủy không bị “giải quyết” bằng cách xóa dữ liệu. Chỉ được để mở theo chính sách đã phê duyệt, có đầu mối và cảnh báo cụ thể.

**Nhánh biên:** nếu viện phí chưa xác nhận, biên bản giữ trạng thái “Chờ đối chiếu”, ghi phần chưa xác nhận và không công bố số dư bằng 0. Nếu `LK-091` phát sinh chỉ định mới trước cam kết, bản kiểm kê cũ không còn đủ căn cứ: dừng ghi, cập nhật phạm vi và duyệt lại theo mục 6. Không sử dụng kết luận thành công ở bảng trên cho hai nhánh này.

## 6. Luồng nghiệp vụ chuyển liên kết

### Bước 1: Lập yêu cầu và xem trước ảnh hưởng

Người lập chọn `BN-G004 → BN-G001`, nhập lý do và gắn căn cứ xác minh. Hệ thống tạo `MG-007`, kiểm tra không trùng đợt đang chạy, rồi lập danh sách đối tượng theo nhóm.

Bản xem trước phải chỉ rõ:

- Mã đối tượng, loại, trạng thái, liên kết cũ và liên kết dự kiến.
- Cách chuyển: đổi liên kết trực tiếp, thêm chỉ mục/ánh xạ, hay chờ xử lý ngoại lệ.
- Đối tượng đã ký, giao dịch đã xác nhận, thông điệp đã gửi ra ngoài.
- Lượt khám đang mở và dữ liệu có thể tiếp tục phát sinh.
- Xung đột lịch; sai khác chủ thể; quan hệ cha-con chưa thống nhất.
- Số lượng và tổng tiền đối chiếu theo từng bên chi trả, không chỉ một tổng gộp.

Trong tình huống, `LH-101` và `LH-201` được đánh dấu chồng thời gian. Hệ thống không tự chọn lịch “mới hơn” hay “cũ hơn” để xóa. Yêu cầu hủy `CD-303` cũng được đưa vào danh sách cần theo dõi, nhưng không được biến thành một lệnh hủy trong đợt chuyển.

### Bước 2: Phê duyệt phạm vi và ngoại lệ

Người duyệt kiểm tra cả hồ sơ chính lẫn hồ sơ nguồn, không chỉ nhấn đồng ý trên một tên người bệnh. Nếu phát hiện `PT-404` thực ra là chứng từ gắn sai của người khác, phải tách ngoại lệ đó để xác minh; không lấy kết quả gộp định danh làm bằng chứng hợp thức hóa chứng từ.

Cần phân biệt:

- **Lỗi chặn chuyển:** chưa xác minh cùng người; không xác định được chủ thể của chứng từ; chuỗi liên kết mâu thuẫn; thiếu quyền; không kiểm soát được dữ liệu đang ghi.
- **Công việc được phép giữ mở có kiểm soát:** lịch hẹn chồng nhau nhưng chủ thể đã rõ; yêu cầu hủy dịch vụ đang chờ duyệt. Đặc tả phải cho biết chính sách cơ sở có cho hoàn tất chuyển khi công việc này còn mở không, ai xử lý và hiển thị cảnh báo ở đâu.

Giả định của bài tập: cho phép hoàn tất **chuyển liên kết** khi hai công việc này còn mở, nhưng phải tạo đầu việc điều phối lịch và giữ nguyên yêu cầu hủy. Không được đánh dấu “mọi vấn đề đã giải quyết”.

### Bước 3: Chốt tập dữ liệu và kiểm soát ghi đồng thời

Vì `LK-091` đang mở, sau bản xem trước có thể phát sinh thêm một chỉ định. Nếu đợt chuyển chỉ dùng danh sách cũ, chỉ định mới sẽ bị bỏ lại.

Một phương án nghiệp vụ minh họa:

1. Ngay trước khi ghi chuyển, kiểm tra lại phiên bản của hai hồ sơ và tập đối tượng liên quan.
2. Khóa ngắn việc thay đổi định danh và tạo liên kết mới dưới mã nguồn trong phạm vi đợt chuyển.
3. Nếu tập đối tượng đã thay đổi so với phạm vi được duyệt, dừng ghi, cập nhật danh sách ảnh hưởng và yêu cầu duyệt lại khi thay đổi vượt phạm vi đã cho phép.
4. Trong khoảng chuyển, ghi nhận yêu cầu đến muộn vào hàng chờ có mã giao dịch; không âm thầm bỏ yêu cầu hoặc tạo thêm hồ sơ định danh.
5. Sau khi cam kết thành công, giải quyết mã nguồn về hồ sơ chính trước khi xử lý yêu cầu đang chờ, đồng thời giữ mã nguồn ban đầu trong dấu vết.

Đây là yêu cầu về tính nhất quán, không nhất thiết buộc mọi hệ thống dùng cùng một loại khóa kỹ thuật. Nếu chọn kiểm soát phiên bản hoặc cơ chế khác, vẫn phải chứng minh không có “khoảng trống” để dữ liệu mới rơi khỏi danh sách chuyển.

### Bước 4: Ghi thay đổi theo đúng loại đối tượng

Với dữ kiện đã chốt:

- `LH-201`, `LH-202` chuyển chủ thể hiện hành sang `BN-G001`; `LH-101` không bị tạo lại.
- `LK-091`, `LK-092` tiếp tục giữ mã lượt. `LK-091` vẫn gắn `LH-202`; `LK-092` vẫn không có lịch hẹn.
- `CD-301`, `CD-302`, `CD-303` giữ nguyên lượt khám và trạng thái của mình. Nếu có mã người bệnh phục vụ vận hành, mã đó được đồng bộ về hồ sơ chính.
- `KQ-302` vẫn là phiên bản 1 đã ký của `CD-302`. Chỉ mục được đưa về hồ sơ chính; tài liệu đã ký không bị sửa để thay mã hồ sơ.
- `BK-401`, `PT-402`, `BK-403`, `PT-404` vẫn giữ mã, số tiền, đối ứng và người trả tiền. Chỉ mục hoặc ánh xạ cho phép tra cứu chúng từ `BN-G001` và thấy được nguồn phát sinh `BN-G004`.
- `BH-501` vẫn là cùng yêu cầu chi trả. Không phát sinh yêu cầu thanh toán thứ hai chỉ vì đổi liên kết định danh nội bộ.
- `BN-G004` trở thành mã nguồn đã gộp, có liên kết đến `BN-G001`, không tiếp tục được chọn làm hồ sơ độc lập cho giao dịch mới.

Không xóa vật lý hồ sơ nguồn để đạt điều kiện “chỉ còn một hồ sơ”. Mã nguồn còn cần cho truy vết, đối chiếu chứng từ cũ và thông điệp từ hệ thống khác.

### Bước 5: Đối chiếu rồi mới hoàn tất

Đợt chuyển đi qua các trạng thái có ý nghĩa rõ ràng:

```mermaid
flowchart TD
    D["Nháp"] --> P["Chờ duyệt"]
    P --> A["Đã duyệt"]
    A --> V["Kiểm tra lại phạm vi và phiên bản"]
    V -->|Không thay đổi| M["Đang chuyển"]
    V -->|Có phát sinh ngoài phạm vi| P
    M --> C["Chờ đối chiếu"]
    C -->|Đủ xác nhận và bất biến đạt| F["Hoàn tất chuyển liên kết"]
    A -->|Phát hiện lỗi chặn| X["Có lỗi hoặc cần xử lý ngoại lệ"]
    M -->|Lỗi thực hiện| X
    C -->|Sai lệch đối chiếu| X
    X --> R["Xác minh trạng thái từng phần"]
    R -->|Đủ điều kiện thử lại an toàn| M
```

“Hoàn tất” chỉ được dùng sau khi đã xác nhận các quan hệ và số liệu bắt buộc. Nếu liên kết chính đã ghi nhưng chỉ mục kết quả chưa cập nhật, trạng thái là chờ đồng bộ/đối chiếu, không phải hoàn tất. Màn hình cần cho người có quyền biết dữ liệu đang ở đâu và có đường tra cứu được kiểm soát, tránh hiểu nhầm là mất kết quả.

Trong một hệ thống có chung cơ sở dữ liệu, có thể cam kết các cập nhật và nhật ký cùng một giao dịch. Khi lịch hẹn, tài liệu, viện phí và bảo hiểm nằm ở nhiều hệ thống, không thể mặc định một nút bấm đã làm tất cả thành công. Khi đó cần theo dõi xác nhận bền vững từ từng hệ thống, cơ chế thử lại an toàn và danh sách phần chưa hoàn tất.

Đối với thông điệp ra ngoài, nếu đối tác không hỗ trợ đổi định danh trực tiếp, lưu ánh xạ nội bộ và chuyển sang quy trình hiệu chỉnh được chấp nhận. Không gửi lại một thông điệp tạo mới để “ép” dữ liệu xuất hiện dưới mã chính.

## 7. Những bất biến phải kiểm chứng

Bất biến là điều phải giữ đúng trước và sau chuyển, trừ thay đổi đã được chỉ rõ trong phạm vi duyệt.

### 7.1. Bất biến định danh và liên kết

1. Một mã nguồn có đúng một đích chính đang hiệu lực; không có vòng `A → B → A`.
2. Mã lịch hẹn, mã lượt khám, mã chỉ định, mã kết quả và mã chứng từ không thay đổi do thao tác liên kết.
3. Tập mã đối tượng sau chuyển bằng hợp của các tập đã duyệt trước chuyển, cộng/trừ đúng những phát sinh được kiểm soát. Đủ số lượng nhưng sai mã vẫn là lỗi.
4. Chủ thể hiện hành của chỉ định nhất quán với chủ thể của lượt khám; kết quả vẫn thuộc đúng chỉ định.
5. Liên kết lịch hẹn với lượt khám được giữ nguyên. Không tự tạo lịch hẹn cho lượt tiếp nhận trực tiếp và không tự sinh lượt khám cho lịch chưa tiếp nhận.
6. Trạng thái nghiệp vụ không bị “tiện thể” thay đổi: đang chờ không thành đã thực hiện, đã kết thúc không thành đang mở.
7. Mã hồ sơ nguồn còn trong bản chụp lịch sử đã ký hoặc nhật ký là hợp lệ nếu đã có ánh xạ rõ ràng. Không dùng tiêu chí máy móc “không còn chuỗi BN-G004 ở đâu” để nghiệm thu.

### 7.2. Bất biến chứng từ, kết quả và tiền

- Số chứng từ, nội dung đã ký và thông tin xác nhận không bị viết lại âm thầm.
- Không phát sinh thêm phiếu thu khi thử lại đợt chuyển; không mất liên kết từ bảng kê đến phiếu thu gốc.
- Giá trị đã ghi nhận, số đã thu, số đã hoàn và số còn phải thu không đổi chỉ vì đổi hồ sơ tra cứu.
- Phần người bệnh, bảo hiểm và doanh nghiệp chịu được đối chiếu riêng. Một tổng 1.200.000 đồng đúng không đủ chứng minh chuyển đúng nếu đã đổi nhầm 600.000 đồng từ bảo hiểm sang người bệnh.
- Căn cứ quyền lợi tại thời điểm dịch vụ được giữ nguyên. Thông tin thẻ đang có trên hồ sơ chính không được tự áp ngược cho mọi lượt khám quá khứ.
- Người nộp tiền hoặc người nhận hoàn không nhất thiết là người bệnh. Liên kết về hồ sơ chính không cho phép thay họ bằng tên trên hồ sơ chính.

### 7.3. Bất biến truy cập

Gộp định danh không phải là cấp quyền đọc dữ liệu. Quyền xem được đánh giá lại trên từng loại đối tượng và phạm vi công việc:

- Nhân viên điều phối có thể cần biết một lịch trùng giờ nhưng không cần đọc nội dung kết quả.
- Thu ngân được đối chiếu mã lượt, bảng kê và thanh toán trong phạm vi nhiệm vụ, không vì vậy có quyền điều chỉnh kết quả.
- Một tài liệu có hạn chế truy cập riêng phải giữ hạn chế đó khi xuất hiện dưới hồ sơ chính.
- Người đại diện, tài khoản cổng người bệnh hoặc tài khoản ứng dụng đã liên kết với hồ sơ nguồn không được tự động thừa hưởng toàn bộ dữ liệu hồ sơ chính chỉ vì gộp. Phải kiểm tra lại căn cứ và phạm vi ủy quyền/liên kết tài khoản.
- Nếu có nhiều cơ sở hoặc đơn vị vận hành, quan hệ cùng người không tự xóa ranh giới quyền xem giữa các đơn vị.

Trong nhật ký và báo cáo chuyển, ưu tiên mã đối tượng, mã hồ sơ và loại lỗi. Không sao chép toàn bộ nội dung kết quả hoặc thông tin nhạy cảm vào một báo cáo mà người vận hành không có quyền đọc.

## 8. Các công việc phát sinh sau chuyển phải đi bằng luồng riêng

### 8.1. Hai lịch hẹn chồng giờ

Sau chuyển, `BN-G001` có cả `LH-101` và `LH-201`. Hệ thống cảnh báo hai khoảng thời gian giao nhau, giữ nguyên cả hai lịch và giao điều phối xử lý theo thẩm quyền. Nếu một lịch được đổi hoặc hủy sau xác nhận, phải có sự kiện thay đổi lịch riêng với lý do và người thực hiện.

Không giải quyết bằng cách gộp hai mã lịch thành một, vì từng lịch có thể có nguồn lực, đặt cọc hoặc lịch sử thông báo khác nhau. Nếu chính sách cơ sở không cho phép hoàn tất gộp khi còn lịch trùng, trạng thái đợt chuyển phải thể hiện đang chờ xử lý, không được xóa cảnh báo để qua bước kiểm tra.

### 8.2. Hủy dịch vụ đã thu tiền

`CD-303` đã thu 200.000 đồng nhưng mới có yêu cầu hủy, chưa được duyệt. Chuyển liên kết không thay trạng thái yêu cầu, không hủy bảng kê và không hoàn tiền.

Giả sử **sau khi đợt chuyển đã hoàn tất**, người có quyền duyệt hủy toàn bộ `CD-303` và duyệt hoàn 200.000 đồng cho đúng người đã nộp, không có phí giữ lại trong tình huống này. Khi đó luồng riêng phải:

1. Ghi sự kiện hủy và căn cứ được duyệt trên `CD-303`.
2. Tạo khoản điều chỉnh 200.000 đồng đối ứng `BK-403`, không xóa bảng kê gốc.
3. Tạo giao dịch hoàn 200.000 đồng tham chiếu `PT-404`, kiểm tra chưa hoàn trước đó.
4. Giữ phiếu thu 200.000 đồng ban đầu và chứng từ hoàn; từ hồ sơ chính tra cứu được cả chuỗi.

Sau luồng hủy/hoàn giả định này, giá trị sau điều chỉnh là 1.000.000 đồng; người bệnh còn chịu 300.000 đồng; thu ròng từ người bệnh là `500.000 − 200.000 = 300.000` đồng. Phần bảo hiểm 600.000 đồng và doanh nghiệp 100.000 đồng của `BK-401` không đổi.

Các số này **không** được đưa vào kết quả nghiệm thu “ngay sau chuyển” ở mục 5.2, vì chúng thuộc một sự kiện nghiệp vụ khác, xảy ra sau đó.

### 8.3. Điều chỉnh kết quả có lưu vết

`KQ-302` không cần phiên bản mới chỉ vì đổi hồ sơ tra cứu. Nếu sau đó phát sinh yêu cầu điều chỉnh kết quả, người có thẩm quyền thực hiện theo luồng điều chỉnh riêng:

- Xác định kết quả và phiên bản bị điều chỉnh.
- Ghi lý do, người thực hiện, thời điểm, người xác nhận/ký theo quy trình cơ sở.
- Lưu phiên bản trước và phiên bản thay thế; chỉ rõ phiên bản nào đang có hiệu lực.
- Liên kết cả hai với cùng chỉ định, lượt khám và hồ sơ chính qua chuỗi truy vết.
- Theo dõi việc chuyển bản điều chỉnh đến nơi đã nhận khi quy trình áp dụng yêu cầu điều đó.

Người bệnh và người có quyền xem không được nhìn thấy hai bản đều mang nhãn “hiện hành” mà không biết bản nào thay thế bản nào. Chuyển liên kết và điều chỉnh nội dung phải có mã thao tác, lý do và quyền thực hiện khác nhau.

## 9. Thử lại, gián đoạn và sửa nhầm

### 9.1. Thử lại không tạo bản sao

Mỗi thao tác chuyển một quan hệ cần được nhận diện bằng một khóa ổn định, chẳng hạn tổ hợp `mã đợt chuyển + mã đối tượng + loại quan hệ`. Khi nhận lại cùng yêu cầu, hệ thống kiểm tra kết quả đã cam kết thay vì tạo mới đối tượng.

Ví dụ, hệ thống tài liệu đã cập nhật chỉ mục `KQ-302`, nhưng phản hồi bị gián đoạn. Lần thử lại phải xác nhận `KQ-302` đã thuộc chỉ mục của `BN-G001` trong `MG-007`, không tạo một kết quả thứ hai hoặc phiên bản 2.

Tương tự, thông điệp thanh toán gửi đến bằng mã nguồn sau chuyển phải được giải quyết về mã chính nhưng vẫn giữ mã giao dịch bên gửi. Hai lần nhận cùng thông điệp không tạo hai phiếu thu.

### 9.2. Chuyển một phần không được báo thành công toàn bộ

Giả sử lịch hẹn và lượt khám đã chuyển, nhưng hệ thống viện phí chưa xác nhận. Màn hình cần thể hiện phần đã làm, phần chờ, lỗi cuối cùng và người chịu trách nhiệm. Không cho người dùng suy luận rằng số dư bằng 0 chỉ vì danh sách viện phí tạm thời chưa hiện dưới hồ sơ chính.

Phương án tiếp tục hoặc bù trừ phải dựa trên trạng thái thực tế của từng hệ thống. Không dùng một lệnh “khôi phục tất cả” không biết đối tượng nào đã có giao dịch mới sau chuyển.

### 9.3. Phát hiện gộp sai không phải đảo mã hàng loạt

Nếu hồ sơ chính đã phát sinh lịch, chỉ định hoặc thanh toán mới, đổi mọi liên kết ngược về hồ sơ nguồn có thể mang theo cả dữ liệu không thuộc hồ sơ nguồn ban đầu. Cần một quy trình hiệu chỉnh riêng:

- Tạm ngăn các thao tác có nguy cơ làm sai thêm trong phạm vi cần thiết.
- Xác định từng đối tượng dựa trên danh sách trước chuyển, nhật ký và giao dịch mới.
- Phê duyệt chủ thể đúng cho từng đối tượng; phối hợp bộ phận phụ trách tài liệu, viện phí và hệ thống ngoài.
- Lưu dấu vết hiệu chỉnh, không xóa dấu vết đợt chuyển cũ.
- Đối chiếu lại truy cập và bên chịu tiền sau sửa.

Khả năng đọc lại hồ sơ nguồn qua bí danh không đồng nghĩa có thể tự động hoàn tác mọi hậu quả nghiệp vụ.

## 10. Nhật ký và bằng chứng nghiệm thu

Một nhật ký đủ dùng để điều tra không chỉ ghi “đã gộp thành công”. Mỗi đợt cần lưu tối thiểu:

| Nhóm thông tin | Nội dung cần truy được |
|---|---|
| Quyết định | Mã đợt, hồ sơ nguồn/chính, lý do, căn cứ xác minh, người lập, người duyệt |
| Phạm vi | Danh sách mã đối tượng, loại quan hệ, phiên bản hoặc mốc kiểm kê |
| Thay đổi | Liên kết cũ/mới, cách xử lý, thời điểm, tác nhân người dùng hoặc dịch vụ |
| Đồng bộ | Mã yêu cầu sang hệ thống khác, trạng thái xác nhận, số lần thử, lỗi còn mở |
| Đối chiếu | Tập mã và số lượng trước/sau; tổng tiền theo loại và từng bên chi trả |
| Ngoại lệ | Lịch chồng, yêu cầu hủy đang mở, dữ liệu bị giữ lại, người xử lý và kết luận |
| Truy cập | Vai trò dùng để thực hiện; quyết định cho phép/từ chối đối với thao tác nhạy cảm |

Nhật ký cần được bảo vệ khỏi sửa/xóa tùy tiện và chỉ người có quyền mới xem được. Chính sách lưu giữ được xác định bởi cơ sở theo nghĩa vụ áp dụng; không tự đặt một thời hạn chung cho mọi dữ liệu trong đặc tả này.

### Tiêu chí chấp nhận cho `MG-007`

| Mã | Tình huống kiểm chứng | Kết quả mong đợi |
|---|---|---|
| AC-01 | Chuyển đúng danh sách đã duyệt | Từ `BN-G001` tìm được đúng 3 lịch, 2 lượt, 3 chỉ định, 1 kết quả, 2 bảng kê, 2 phiếu thu và 1 yêu cầu chi trả; mã đối tượng không đổi |
| AC-02 | Mở `LH-202` và `LK-091` từ hồ sơ chính | Liên kết hai chiều vẫn đúng; `LK-092` không bị gắn lịch hẹn giả |
| AC-03 | Kiểm tra lịch tương lai | Cảnh báo `LH-101` và `LH-201` chồng giờ; cả hai lịch còn nguyên cho đến khi có quyết định lịch riêng |
| AC-04 | Đối chiếu viện phí ngay sau chuyển | Giữ 1.200.000 đồng giá trị bảng kê, 500.000 đồng đã thu từ người bệnh, 600.000 đồng bảo hiểm chịu và 100.000 đồng doanh nghiệp chịu; chưa hoàn tiền |
| AC-05 | Mở kết quả đã ký | `KQ-302` vẫn có một phiên bản 1 đã ký, truy vết được hồ sơ nguồn; không phát sinh chữ ký hoặc phiên bản mới do chuyển |
| AC-06 | Thử lại cùng đợt sau mất phản hồi | Không tăng số lịch, lượt, kết quả, chứng từ hoặc yêu cầu thanh toán |
| AC-07 | Có chỉ định mới phát sinh trước thời điểm ghi chuyển | Kiểm tra phiên bản phát hiện thay đổi; không tiếp tục bằng danh sách cũ; đối tượng mới được xử lý theo phạm vi duyệt lại hoặc cơ chế đã được duyệt |
| AC-08 | Nhân viên chỉ có quyền điều phối mở hồ sơ sau gộp | Xem được thông tin lịch cần thiết; không vì gộp mà đọc được nội dung kết quả bị hạn chế |
| AC-09 | Nhập mã nguồn khi tạo giao dịch mới sau hoàn tất | Hệ thống dẫn về hồ sơ chính theo quy trình kiểm tra định danh; không tạo giao dịch độc lập dưới nguồn đã gộp; có dấu vết mã nhập ban đầu |
| AC-10 | Hệ thống viện phí chưa xác nhận đồng bộ | Đợt chuyển chưa được báo hoàn tất; màn hình không trình bày dữ liệu chưa có như số dư bằng 0 |
| AC-11 | Chạy luồng hủy/hoàn riêng sau chuyển | Giữ `PT-404`; có điều chỉnh và chứng từ hoàn 200.000 đồng, thu ròng người bệnh còn 300.000 đồng; không thay đổi phần bảo hiểm/doanh nghiệp |
| AC-12 | Chạy luồng điều chỉnh kết quả riêng sau chuyển | Giữ phiên bản 1, tạo phiên bản thay thế có căn cứ và quyền hợp lệ; phân biệt rõ bản hiện hành và lịch sử |

Khi viết kịch bản kiểm thử, kiểm tra cả trang danh sách, chi tiết đối tượng, báo cáo đối chiếu và khả năng tra cứu bằng mã nguồn. Một màn hình hồ sơ chính trông đầy đủ chưa đủ chứng minh không còn liên kết mồ côi trong hệ thống khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi tất cả trường chứa mã nguồn, kể cả trong bản đã ký | Nhầm liên kết hiện hành với thông tin lịch sử; bản gốc mất tính toàn vẹn | Phân loại từng đối tượng trước chuyển. Sai: sửa mã trong `KQ-302` đã ký. Đúng: giữ phiên bản 1, cập nhật chỉ mục và ánh xạ nguồn |
| Hợp nhất `LK-091` và `LK-092` vì đã cùng người | Nhầm hồ sơ định danh với sự kiện tiếp nhận; dịch vụ và chứng từ bị gắn sai lượt | Giữ hai mã lượt; đối chiếu `LH-202 → LK-091`, `CD-302 → LK-092`; không tạo lịch cho lượt trực tiếp |
| Xóa `BK-403`, `PT-404` khi thấy yêu cầu hủy `CD-303` | Xem yêu cầu đang chờ như quyết định đã duyệt; mất chứng từ thu và có nguy cơ hoàn sai | Chuyển liên kết mà giữ yêu cầu chờ. Khi được duyệt riêng mới lập điều chỉnh và hoàn tham chiếu giao dịch gốc, có kiểm tra chưa hoàn |
| Chỉ so tổng 1.200.000 đồng rồi chấp nhận chuyển | Bỏ qua trách nhiệm chi trả; tổng có thể đúng trong khi 600.000 đồng bảo hiểm bị đẩy sang người bệnh | Đối chiếu riêng người bệnh 500.000, bảo hiểm 600.000, doanh nghiệp 100.000 đồng cùng khoản đã thu/còn phải thu ngay sau chuyển |
| Báo hoàn tất khi lịch/lượt đã chuyển nhưng viện phí chưa phản hồi | Nhầm thành công cục bộ với thành công toàn đợt; màn hình thiếu dữ liệu bị hiểu là không nợ | Giữ “Chờ đối chiếu”, hiển thị phần chưa xác nhận; thử lại bằng khóa ổn định, không tạo lại phiếu thu hoặc `BH-501` |
| Cho tài khoản đại diện hoặc điều phối xem toàn bộ hồ sơ chính | Suy diễn cùng người đồng nghĩa cùng quyền truy cập; lộ dữ liệu ngoài phạm vi ủy quyền | Đánh giá quyền theo từng đối tượng, vai trò và căn cứ đại diện. Giữ hạn chế kết quả; từ chối thao tác ngoài quyền và ghi nhật ký |

## Bài thực hành

Mỗi bài là một nhánh độc lập trên dữ liệu giả lập của mục 5; không cộng dồn thay đổi giữa các bài. Không sử dụng thông tin người bệnh thật.

### Bài 1. Lập bảng chuyển liên kết tối thiểu

**Đầu vào:** `BN-G004 → BN-G001`; `LH-202` đã tiếp nhận thành `LK-091`; `LK-092` không có lịch hẹn; `KQ-302` phiên bản 1 đã ký thuộc `CD-302 → LK-092`. Chưa có yêu cầu điều chỉnh kết quả.

**Đầu ra:** lập bảng bốn dòng cho `LH-202`, `LK-091`, `LK-092`, `KQ-302`, gồm cách liên kết về hồ sơ chính, quan hệ phải giữ và dữ liệu không được sửa. Thêm một tiêu chí phân biệt lỗi “mất lượt khám” với việc chỉ mục chưa đồng bộ.

### Bài 2. Đặc tả cảnh báo lịch chồng sau gộp

**Đầu vào:** `LH-101` ở `R-A`, 16/09/2026 từ 09:15 đến 09:45; `LH-201` ở `R-B`, cùng ngày từ 09:00 đến 09:30. Cả hai được xác nhận, chưa tiếp nhận; hai nguồn lực khác nhau. Chính sách giả lập cho hoàn tất chuyển nếu giữ cả hai lịch và giao đầu việc điều phối.

**Đầu ra:** xác định khoảng chồng theo người và có hay không xung đột chiếm chỗ trên cùng nguồn lực; viết ba tiêu chí Given–When–Then cho phát hiện, bảo toàn lịch và điều phối sau chuyển. Nêu điều kiện để một lịch có thể được đổi/hủy.

### Bài 3. Đối chiếu hủy dịch vụ đã thu tiền

**Đầu vào:** ngay sau chuyển, tổng bảng kê 1.200.000 đồng; người bệnh chịu/đã nộp 500.000 đồng; bảo hiểm chịu/chưa trả 600.000 đồng; doanh nghiệp chịu/chưa trả 100.000 đồng. Sau đó, người có quyền duyệt hủy toàn bộ `CD-303`, điều chỉnh `BK-403` và hoàn 200.000 đồng đối ứng `PT-404` cho đúng người nộp; không giữ lại phí, không có điều chỉnh khác.

**Đầu ra:** lập bảng “ngay sau chuyển / sau hủy và hoàn” cho giá trị sau điều chỉnh, trách nhiệm từng bên, thu gốc, hoàn, thu ròng và phải thu còn lại. Liệt kê chứng từ cần giữ/tạo, cùng quy tắc xử lý nếu nhận lại yêu cầu hoàn đã hoàn tất.

### Bài 4. Nghiệm thu gián đoạn, truy cập và kết quả

**Đầu vào:** `MG-007` đã cam kết ánh xạ nguồn sang chính; lịch/lượt đã xác nhận, viện phí chưa xác nhận. Hệ thống tài liệu đã đưa `KQ-302` phiên bản 1 vào chỉ mục chính nhưng mất phản hồi. Nhân viên chỉ có quyền điều phối thử mở nội dung kết quả bị hạn chế. Ở một bước sau khi chuyển đã hoàn tất, nhân sự có thẩm quyền nhận yêu cầu hiệu chỉnh kết quả được duyệt, tạo phiên bản 2 thay phiên bản 1.

**Đầu ra:** viết năm ca kiểm thử Given–When–Then: trạng thái chờ viện phí, thử lại chỉ mục kết quả, quyền của điều phối, lưu vết phiên bản thay thế và tra cứu bằng mã nguồn. Mỗi ca nêu bằng chứng cần quan sát; tách mốc chuyển liên kết khỏi mốc điều chỉnh kết quả.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Đối tượng | Liên kết về hồ sơ chính | Quan hệ và dữ liệu giữ nguyên |
|---|---|---|
| `LH-202` | Đổi người bệnh hiện hành sang `BN-G001` | Giữ mã, thời gian, nguồn lực, trạng thái đã tiếp nhận và quan hệ `LK-091` |
| `LK-091` | Đổi người bệnh hiện hành sang `BN-G001` | Giữ mã lượt, trạng thái đang mở và lịch gốc `LH-202` |
| `LK-092` | Đổi người bệnh hiện hành sang `BN-G001` | Giữ mã, trạng thái đã kết thúc, không tự gán lịch hẹn |
| `KQ-302` | Thêm/cập nhật chỉ mục, ánh xạ tra cứu về `BN-G001` | Giữ bản ký phiên bản 1 và chuỗi `CD-302 → LK-092`, không tạo phiên bản mới |

Tiêu chí: khi danh sách chính chỉ có một lượt, đối chiếu mã trong kho nghiệp vụ và trạng thái chỉ mục. Nếu `LK-092` còn đúng liên kết nhưng chỉ mục chưa xác nhận, hiển thị “chưa đồng bộ”, không báo đã đủ; nếu mất mã hoặc bị ghép vào `LK-091`, đối chiếu nghiệp vụ không đạt. Cả hai trường hợp đều chưa đủ điều kiện kết luận hoàn tất.

**Bài 2.** Hai khoảng giao nhau từ 09:15 đến 09:30, dài 15 phút. Đây là xung đột lịch theo cùng người, không phải trùng chỗ trên một nguồn lực vì `R-A ≠ R-B`.

1. **Given** hai lịch trên đã về cùng hồ sơ, **When** kiểm tra giao thời gian, **Then** cảnh báo đúng hai mã và khoảng chồng 15 phút; không gán lỗi cùng nguồn lực.
2. **Given** cảnh báo đã nhận diện, **When** hoàn tất liên kết theo chính sách giả lập, **Then** giữ cả hai mã, giờ, trạng thái và nguồn lực; đợt hoàn tất vẫn liên kết tới đầu việc điều phối đang mở.
3. **Given** có đầu việc điều phối, **When** người có quyền xử lý, **Then** chỉ đổi/hủy lịch theo xác nhận và quy trình được duyệt, ghi lý do, người thực hiện, thời điểm và sự kiện riêng. Không sửa lịch chỉ để làm sạch cảnh báo, vì mỗi lịch có lịch sử độc lập.

**Bài 3.** Đơn vị đồng:

| Chỉ tiêu | Ngay sau chuyển | Sau hủy và hoàn |
|---|---:|---:|
| Giá trị sau điều chỉnh | 1.200.000 | 1.000.000 |
| Người bệnh chịu | 500.000 | 300.000 |
| Bảo hiểm chịu | 600.000 | 600.000 |
| Doanh nghiệp chịu | 100.000 | 100.000 |
| Thu gốc từ người bệnh | 500.000 | 500.000 |
| Đã hoàn cho người bệnh | 0 | 200.000 |
| Thu ròng người bệnh | 500.000 | 300.000 |
| Còn phải thu người bệnh | 0 | 0 |
| Còn phải thu bảo hiểm | 600.000 | 600.000 |
| Còn phải thu doanh nghiệp | 100.000 | 100.000 |

Giữ `BK-401`, `BK-403`, `PT-402`, `PT-404` và `BH-501`; tạo sự kiện hủy `CD-303`, điều chỉnh 200.000 đồng đối ứng `BK-403`, chứng từ hoàn 200.000 đồng tham chiếu `PT-404` và căn cứ duyệt/đúng người nhận. Không xóa bảng kê/thu gốc: sau điều chỉnh, `300.000 + 600.000 + 100.000 = 1.000.000`. Khi nhận lại cùng yêu cầu hoàn, tra giao dịch đã cam kết và trả kết quả cũ, không tạo hoàn thứ hai; kiểm soát cả số hoàn lũy kế và khóa yêu cầu để tránh hoàn vượt số được duyệt.

**Bài 4.**

| Ca | Given–When–Then | Bằng chứng quan sát |
|---|---|---|
| 1. Đồng bộ một phần | Given viện phí chưa xác nhận; When mở trạng thái đợt; Then “Chờ đối chiếu”, nêu phần chờ, không trình bày thiếu viện phí như số dư 0 | Trạng thái đợt, mã yêu cầu viện phí và danh sách xác nhận từng hệ thống |
| 2. Thử lại chỉ mục | Given chỉ mục đã ghi nhưng mất phản hồi; When gửi lại cùng khóa `MG-007 + KQ-302 + loại quan hệ`; Then xác nhận liên kết cũ, vẫn chỉ một `KQ-302` phiên bản 1 ở mốc chuyển | Tập mã kết quả trước/sau, nhật ký lần thử và chỉ mục đã cam kết |
| 3. Đúng quyền | Given người dùng chỉ có quyền điều phối; When mở kết quả hạn chế; Then từ chối nội dung, không vì gộp mà mở rộng quyền | Quyết định quyền và nhật ký từ chối; không chép nội dung kết quả vào log điều phối |
| 4. Điều chỉnh riêng | Given chuyển đã hoàn tất và hiệu chỉnh được duyệt; When người có thẩm quyền tạo phiên bản 2; Then phiên bản 1 còn lịch sử, phiên bản 2 là hiện hành, cả hai vẫn thuộc `CD-302 → LK-092` | Mã thao tác điều chỉnh khác `MG-007`, lý do, người thực hiện/xác nhận, thời điểm và quan hệ thay thế |
| 5. Mã nguồn | Given `BN-G004` đã là nguồn gộp; When người có quyền tra cứu mã đó; Then dẫn tới `BN-G001`, hiển thị nguồn phù hợp quyền, không tạo giao dịch độc lập dưới nguồn | Ánh xạ nguồn/chính, kết quả tra cứu và dấu vết mã đã nhập |

Các ca 1–3 kiểm tra mốc chuyển/đồng bộ; ca 4 là sự kiện xảy ra sau hoàn tất, không được dùng phiên bản 2 để nghiệm thu ảnh chụp ban đầu. Ca 5 không miễn kiểm tra định danh và quyền chỉ vì hệ thống đã tìm thấy ánh xạ.

</details>

## Câu hỏi tự kiểm tra

Sử dụng nguyên dữ kiện ở mục 5; mỗi câu dưới đây là một nhánh độc lập, không cộng dồn thay đổi giữa các câu.

1. Sau chuyển, màn hình hồ sơ chính có ba lịch nhưng chỉ một lượt khám. Nhân viên giải thích: “Hai lượt cùng người nên hệ thống gộp lại.” Đợt chuyển có đạt không? Cần đối chiếu những mã nào?
2. Tổng viện phí sau chuyển vẫn là 1.200.000 đồng, nhưng hệ thống ghi người bệnh chịu 1.100.000 đồng, doanh nghiệp chịu 100.000 đồng và bảo hiểm chịu 0 đồng. Tổng đúng có đủ nghiệm thu không?
3. Hồ sơ chính thấy `KQ-302`, nhưng tài liệu đã ký vẫn ghi mã hồ sơ nguồn tại thời điểm lập. Có phải bắt buộc sửa tài liệu gốc không?
4. Yêu cầu chuyển đã được duyệt. Trước khi cam kết, `LK-091` có thêm một chỉ định mới. Hệ thống chỉ chuyển ba chỉ định ban đầu rồi báo hoàn tất. Lỗi nằm ở đâu?
5. `CD-303` đang chờ duyệt hủy. Nhân viên đề nghị xóa `BK-403` và `PT-404` để hồ sơ chính không còn khoản “không dùng”. Cách xử lý phù hợp là gì?
6. Tài khoản đại diện từng xem được dữ liệu của hồ sơ nguồn. Có thể tự động cho tài khoản đó xem mọi lượt khám của hồ sơ chính không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không đạt. Phải còn riêng `LK-091` và `LK-092`; kiểm tra tập mã lượt, quan hệ `LH-202 → LK-091`, ba chỉ định và các chứng từ gắn với từng lượt. Không hợp nhất lượt chỉ vì cùng người.
2. Không đủ. Đã đổi sai trách nhiệm chi trả 600.000 đồng. Cần giữ người bệnh 500.000 đồng, bảo hiểm 600.000 đồng và doanh nghiệp 100.000 đồng ngay sau chuyển, đồng thời đối chiếu số đã thu/còn phải thu.
3. Không tự sửa. Giữ thông tin lịch sử đã ký và có ánh xạ/chỉ mục hợp lệ để tìm từ hồ sơ chính. Nếu phát hiện nội dung định danh trên tài liệu thực sự sai, mở luồng hiệu chỉnh riêng theo thẩm quyền, không dùng chuyển liên kết để viết lại bản gốc.
4. Lỗi kiểm soát dữ liệu đồng thời và chốt phạm vi. Phải phát hiện tập dữ liệu thay đổi, xử lý đối tượng mới theo cơ chế được duyệt và đối chiếu lại trước khi báo hoàn tất.
5. Giữ chứng từ gốc. Đợt chuyển không tự hủy dịch vụ. Nếu yêu cầu được duyệt riêng thì tạo điều chỉnh và hoàn có tham chiếu, đúng người nhận, đúng số tiền, không xóa lịch sử thu.
6. Không. Phải kiểm tra lại danh tính, căn cứ đại diện và phạm vi truy cập. Gộp hồ sơ định danh không phải một quyết định chia sẻ dữ liệu.

</details>

## Checklist nghiệm thu

- [ ] Đã xác minh nguồn/chính cùng người, có căn cứ chọn hồ sơ chính, người lập/duyệt hợp lệ và không có vòng ánh xạ hoặc đợt chuyển cạnh tranh.
- [ ] Bản kiểm kê chứa đúng tập mã đã duyệt; kiểm tra phiên bản trước cam kết bắt được đối tượng mới và có phương án xử lý yêu cầu đến muộn.
- [ ] Giữ đủ 3 lịch, 2 lượt, 3 chỉ định, 1 kết quả, 2 bảng kê, 2 phiếu thu và 1 yêu cầu chi trả của dữ kiện ban đầu, không chỉ so tổng số.
- [ ] `LH-202 → LK-091` còn đúng; `LK-092` vẫn không có lịch; các chỉ định/kết quả vẫn gắn đúng lượt và không đổi trạng thái ngoài phạm vi.
- [ ] `KQ-302` ở mốc chuyển vẫn là phiên bản 1 đã ký; chỉ mục tra cứu được từ chính; mọi hiệu chỉnh về sau có luồng, quyền và chuỗi phiên bản riêng.
- [ ] Ngay sau chuyển giữ 1.200.000 đồng giá trị, người bệnh 500.000, bảo hiểm 600.000, doanh nghiệp 100.000 đồng; thu 500.000, phải thu 700.000, hoàn 0 đồng.
- [ ] Chứng từ gốc, người nộp/nhận và căn cứ quyền lợi theo thời điểm phát sinh được giữ; yêu cầu hủy `CD-303` chưa làm phát sinh hoàn khi chưa được duyệt riêng.
- [ ] Cảnh báo `LH-101`/`LH-201` còn đúng và có đầu mối xử lý; không lịch nào bị xóa hoặc tự đổi giờ để qua nghiệm thu.
- [ ] Đủ xác nhận của từng hệ thống trước khi báo hoàn tất; phần chờ/lỗi được chỉ rõ, không trình bày dữ liệu thiếu như không có nghĩa vụ thanh toán.
- [ ] Thử lại sau mất phản hồi không tăng đối tượng, phiên bản, phiếu thu hoặc yêu cầu chi trả; cùng giao dịch hoàn không được thực hiện hai lần.
- [ ] Tra cứu mã nguồn giải quyết đúng về hồ sơ chính, giữ dấu vết nguồn; sửa gộp nhầm đi bằng quy trình hiệu chỉnh từng đối tượng, không đảo mã hàng loạt.
- [ ] Kiểm tra quyền trên từng đối tượng và tài khoản đại diện không làm lộ kết quả hạn chế; nhật ký đủ trước/sau, tác nhân và lỗi nhưng không sao chép dữ liệu ngoài quyền.

## 11. Chốt nguyên tắc thiết kế

Chuyển liên kết thành công không được đo bằng việc hồ sơ nguồn “trống hết”. Nó được đo bằng việc **đúng đối tượng, đúng chủ thể hiện hành, nguyên vẹn sự kiện quá khứ, đúng quyền truy cập và đúng trách nhiệm viện phí**.

Đặc tả tốt phải trả lời được: đối tượng nào chuyển theo cách nào; quan hệ nào giữ nguyên; dữ liệu mới phát sinh được bắt lại ra sao; tài liệu đã ký được tra cứu thế nào; tiền của từng bên có thay đổi không; ai được làm và ai được xem; khi nào được gọi là hoàn tất. Các xung đột lịch, yêu cầu hủy đã thu tiền và điều chỉnh kết quả phải được xử lý bằng luồng riêng có lưu vết, không bị giấu trong thao tác gộp hồ sơ.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng để tra cứu mô hình và dấu vết dữ liệu ở bản FHIR R4 4.0.1 cố định; không phải khẳng định R4 là bản mới nhất, hay mọi cơ sở bắt buộc dùng FHIR. Các bước duyệt, phân quyền và phân bổ tiền trong bài vẫn là giả định nghiệp vụ cần cơ sở phê duyệt.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html)
   - Tra mục “Patient record merging” và `Patient.link` để đối chiếu quan hệ hồ sơ trùng, hướng `replaced-by`/`replaces` và ý nghĩa hồ sơ còn được sử dụng.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html)
   - Tra `basedOn`, `subject`, `encounter`, `status` và `presentedForm` để phân biệt báo cáo kết quả với yêu cầu dịch vụ, lượt khám và bản báo cáo đã phát hành khi lập danh mục liên kết.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html)
   - Tra hoạt động tạo/sửa/ký một phiên bản, đối tượng đích và tác nhân; dùng để thiết kế bằng chứng nguồn gốc, không đồng nhất đổi chỉ mục với điều chỉnh nội dung kết quả.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html)
   - Tra nhật ký sự kiện, quyết định kiểm soát truy cập và bảo vệ nhật ký; dùng để rà soát ai đã truy cập/thay đổi liên kết và kết quả cho phép hoặc từ chối sau gộp.
