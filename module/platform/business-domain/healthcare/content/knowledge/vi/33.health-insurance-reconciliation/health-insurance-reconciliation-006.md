# Gửi khiếu nại hoặc đề nghị xem xét lại với bằng chứng nguồn

> **Trọng tâm bài học:** Kiểm chứng đường đi của một vé giả lập từ lúc dựng vé đến khi hàng đợi lớp xác nhận, người giữ nhận và khép việc rà soát định tuyến. **Nguyên tắc cốt lõi:** Mỗi lần tiếp nhận phải chốt đúng quan hệ, phiên bản nguồn và hàng đợi; thao tác phát lại không tạo vé hoạt động trùng, còn phiên bản mới không được viết lại lịch sử cũ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt vé tình huống với các đối tượng nghiệp vụ mà mô hình y tế thường tham chiếu.
- Chỉ ra vì sao một dấu nguồn cần định danh phiên bản thay vì nhãn “mới nhất”.
- Mô tả đường đi của một vé vào hàng đợi rà soát nội bộ, gồm người giữ vé và xác nhận tiếp nhận.
- Xử lý lượt định tuyến lặp, sai phiên bản và tranh chấp nhận vé mà không tạo vé hoạt động trùng.
- Dựng lại chuỗi sự kiện của một vé mà không cần xem nội dung nguồn.

## 1. Phạm vi: một vé tình huống đi vào hàng đợi học tập nội bộ

Trong bài này, cụm từ ở tiêu đề chỉ là **nhãn của một tình huống trong lớp học**. Hành vi duy nhất được mô hình hóa là đưa một vé tình huống giả lập vào đúng hàng đợi rà soát nội bộ của lớp. Không có người nhận ngoài lớp và không có tác động đến hoạt động thực tế của cơ sở y tế hay bên bảo hiểm.

“Bằng chứng nguồn” ở đây được hiểu hẹp là **dấu tham chiếu nguồn giả lập có phiên bản** do bộ mô phỏng cấp. Người học chỉ đối chiếu định danh, phiên bản và quan hệ giữa các dấu; không tạo, đọc hay đính kèm tài liệu hỗ trợ hoặc nội dung của chúng. Không đưa dữ liệu người bệnh, thông tin tài chính hay nội dung chuyên môn y tế vào vé.

Bài không hướng dẫn khiếu nại thực tế, nộp yêu cầu, điền biểu mẫu, xác định quyền hoặc thời hạn pháp lý, chuẩn bị tài liệu, liên hệ bên chi trả, thanh toán, xác định điều kiện được hưởng hay đưa ra quyết định tài chính, lâm sàng. Hoàn thành bài chỉ có nghĩa là chứng minh được **một lần định tuyến nội bộ có thể truy vết**.

Toàn bộ mã dưới đây là mã mờ do lớp học đặt ra. `tick_A`, `tick_B` là các nhịp của bộ mô phỏng, không phải ngày giờ và không có quy tắc đổi ra thời gian thực. Nếu dùng điểm, đó là điểm kiểm tra thao tác của lớp, không đổi được ra tiền, quyền lợi hoặc bất kỳ nghĩa vụ nào.

## 2. Không nhầm đối tượng nghiệp vụ với vé điều phối

Trong mô hình vận hành y tế, các đối tượng có vòng đời riêng. Việc đặt cùng một mã lên mọi đối tượng sẽ làm hỏng khả năng xác định việc nào đang được bàn giao. Bảng dưới chỉ phân biệt **loại đối tượng**; bài học không mở hay tái hiện dữ liệu bên trong chúng.

| Loại đối tượng | Vai trò khái niệm trong mô hình y tế | Điều không được suy ra từ việc đưa vé vào hàng đợi |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện một chủ thể xuyên các lần tương tác | Vé không xác nhận hay sửa danh tính |
| Lịch hẹn | Đại diện một lần sắp xếp dự kiến | Vé không đặt mới, đổi hay xác nhận lịch |
| Lượt khám | Đại diện một lần tiếp nhận tương tác cụ thể | Vé không tạo hoặc kết thúc lượt |
| Chỉ định dịch vụ | Đại diện yêu cầu thực hiện một dịch vụ | Vé không thực hiện, hủy hay sửa chỉ định |
| Kết quả | Đại diện đầu ra có vòng đời và phiên bản riêng | Vé không đọc, diễn giải hay điều chỉnh kết quả |
| Vé tình huống | Điều phối một việc rà soát trong lớp | Không phải bất kỳ đối tượng nguồn nào ở trên |

Sự phân biệt này đặc biệt quan trọng trong chương đối soát: một vé đã vào đúng hàng đợi không làm thay đổi trạng thái của đối tượng được nhắc đến. Tương tự, một dòng trên màn hình lớp học khác phiên bản không đủ để kết luận điều gì về thực tế bên ngoài bộ mô phỏng.

**Nguyên tắc tách vòng đời:** trạng thái của vé trả lời “việc rà soát trong lớp đang ở đâu”; dấu nguồn trả lời “vé đang tham chiếu phiên bản giả lập nào”. Hai câu hỏi này không thay thế nhau.

## 3. Đơn vị thông tin tối thiểu để định tuyến

Một vé học tập không cần một bản sao dữ liệu nguồn. Các thuộc tính dưới đây chỉ phục vụ bài tập quản lý hàng đợi; chúng không phải biểu mẫu hay cấu trúc trao đổi với tổ chức bên ngoài.

| Thuộc tính học tập | Ví dụ mờ | Ý nghĩa giới hạn |
|---|---|---|
| Mã tình huống | `scn_7Q2` | Phân biệt ca này với ca khác của lớp |
| Mã vé | `tkt_4M8` | Theo dõi một luồng điều phối |
| Dấu đối tượng giả lập | `obj_8N4` | Chỉ một đối tượng do bộ mô phỏng tạo |
| Dấu nguồn và phiên bản | `src_6V3@v2` | Khóa tham chiếu cố định, không chứa nội dung nguồn |
| Dấu quan hệ nguồn | `rel_9C5` | Cho biết bộ mô phỏng gắn nguồn với đúng đối tượng |
| Mã tuyến nội bộ | `route_5D1` | Chọn hàng đợi lớp học, không phải địa chỉ liên lạc |
| Mã hàng đợi | `q_2H6` | Nơi tiếp nhận duy nhất trong bài |
| Phiên bản vé | `rev_1` | Kiểm tra xung đột khi vé thay đổi |
| Dấu chống lặp | `key_3P7` | Nhận biết cùng một lượt thao tác được gửi lại |
| Nhịp giả lập | `tick_A` | Xác định thứ tự sự kiện trong bộ mô phỏng |

Không dùng họ tên, số định danh cá nhân, nội dung nguồn, địa chỉ tổ chức, số tiền hoặc ghi chú tự do thay cho các mã mờ này. Nếu dữ liệu ngoài lớp vô tình xuất hiện, không sao chép vào vé; dừng nhánh đó trong môi trường học tập và báo giảng viên bằng mã vé.

### Ba lớp kiểm tra khác nhau

1. **Có tham chiếu:** trường định danh không trống.
2. **Đúng quan hệ:** bộ mô phỏng xác nhận dấu nguồn thuộc đúng đối tượng trong cùng tình huống.
3. **Đúng phiên bản:** vé giữ đúng phiên bản đã chốt cho lần định tuyến.

Có trường dữ liệu không có nghĩa là quan hệ đúng. Quan hệ đúng cũng chưa đủ nếu phiên bản bị thay ngầm. Người học không cần xem nội dung nguồn để kiểm tra ba lớp trên: bộ mô phỏng cung cấp kết quả đối chiếu siêu dữ liệu trong lớp.

## 4. Ý nghĩa của dấu nguồn có phiên bản

Giả sử `src_6V3@v2` là dấu nguồn đã gắn vào vé `tkt_4M8`. Sau đó bộ mô phỏng phát sinh `src_6V3@v3`. Vé cũ vẫn phải chỉ đến `@v2` cho đến khi có một sự kiện sửa tham chiếu rõ ràng.

Nếu hệ thống tự diễn giải tham chiếu cũ thành “bản mới nhất”, người rà soát sẽ không còn biết mình đang xem trạng thái nào của bài tập. Lịch sử định tuyến và trạng thái hiện tại có thể trông nhất quán nhưng thực tế đang nói về hai đầu vào khác nhau.

Trong thiết kế này:

- Dấu nguồn đã chốt được giữ nguyên trong sự kiện định tuyến.
- Phiên bản mới không xóa hay ghi đè sự kiện cũ.
- Một thay đổi tham chiếu tạo phiên bản vé mới và có dấu quan hệ kế tiếp.
- Kết quả kiểm tra tham chiếu chỉ xác nhận liên kết trong bộ mô phỏng, không chứng minh nội dung hay tính đúng đắn của bất cứ tài liệu nào.

Khái niệm truy xuất nguồn gốc giúp tách câu hỏi “phiên bản này hình thành từ đâu” khỏi câu hỏi “ai đã thao tác với nó”. HL7 FHIR mô tả vai trò truy xuất nguồn gốc của Provenance và phân biệt với việc ghi nhận sự kiện của AuditEvent. Ở đây chỉ mượn cách phân biệt khái niệm, không tuyên bố vé lớp học là một tài nguyên FHIR. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

## 5. Vai trò và quyền truy cập trong lớp

Không thể coi việc ai có thể nhìn thấy hàng đợi cũng đồng nghĩa với việc người đó có thể sửa mọi vé.

| Vai trò giả lập | Được làm trong bài | Không được làm trong bài |
|---|---|---|
| `role_A` – người dựng vé | Gắn mã tình huống, chọn dấu nguồn do bộ mô phỏng cấp, yêu cầu chuyển vào tuyến nội bộ | Xác nhận thay người nhận hoặc xem vé tình huống khác |
| `role_B` – bộ điều phối | Kiểm tra tuyến và chống lặp, đưa vé vào đúng hàng đợi | Thay dấu nguồn để ép vé qua kiểm tra |
| `role_C` – người nhận rà soát | Nhận vé được phân công, kiểm tra siêu dữ liệu, đánh dấu kết thúc việc rà soát định tuyến | Mở rộng phạm vi truy cập hoặc kết luận về nghiệp vụ thực tế |
| `role_D` – giảng viên quản lý bài | Phân lại người giữ vé, quan sát nhật ký, khởi tạo nhánh phiên bản mới của bài tập | Xóa dấu vết thao tác đã ghi để làm lịch sử có vẻ sạch |

Phân công rà soát là cấp quyền cho **một vé và một tình huống**, không phải cấp quyền xem mọi nguồn. Giao lại vé cần đổi người giữ bằng sự kiện riêng. Người cũ không được tiếp tục cập nhật dựa trên phiên bản vé đã lỗi thời.

Mỗi lần đọc siêu dữ liệu hoặc đổi trạng thái đều phải qua kiểm tra quyền hiện tại. Nhật ký chỉ ghi mã và kết quả thao tác cần thiết cho lớp; không được biến nhật ký thành nơi chép nội dung nguồn.

## 6. Luồng trạng thái của vé

Các trạng thái sau là quy ước riêng của bộ mô phỏng, không phải tên trạng thái bắt buộc theo một tiêu chuẩn hay một quy trình bảo hiểm.

| Trạng thái | Ý nghĩa trong lớp | Điều kiện rời trạng thái |
|---|---|---|
| `NHAP_LOP` | Vé mới, chưa được đưa vào hàng đợi | Có đủ mã tình huống, nguồn có phiên bản và tuyến lớp học |
| `CHO_KIEM_TRA_MA` | Bộ điều phối đang kiểm tra siêu dữ liệu | Kiểm tra quan hệ, quyền và chống lặp hoàn tất |
| `CAN_SUA_THAM_CHIEU` | Có lỗi mã, quan hệ hoặc phiên bản | Người dựng vé sửa tham chiếu bằng phiên bản vé kế tiếp |
| `TRONG_HANG_DOI` | Hàng đợi nội bộ đã xác nhận tiếp nhận | Một người nhận được phân công giữ vé thành công |
| `DANG_RA_SOAT_LOP` | Một người đang rà soát việc định tuyến | Có kết quả kiểm tra định tuyến và sự kiện kết thúc |
| `DA_KHEP_VE_LOP` | Đã kết thúc công việc rà soát vé trong lớp | Không tự mở lại; diễn biến mới dùng vé kế tiếp có liên kết |

```mermaid
flowchart TD
    A[Nháp lớp] --> B[Kiểm tra mã và quyền]
    B -->|Thiếu hoặc sai tham chiếu| C[Cần sửa tham chiếu]
    C -->|Phiên bản vé kế tiếp| B
    B -->|Hợp lệ và không lặp| D[Hàng đợi nội bộ xác nhận nhận vé]
    D --> E[Một người nhận giữ vé]
    E --> F[Rà soát định tuyến trong lớp]
    F --> G[Khép vé lớp và giữ nhật ký]
```

Sơ đồ chỉ mô tả môi trường học tập. Không có nhánh chuyển ra ngoài lớp. `DA_KHEP_VE_LOP` không mang nghĩa bất cứ yêu cầu thực tế nào đã được chấp nhận.

Việc có một đối tượng riêng để theo dõi nhiệm vụ và trạng thái hoàn thành phù hợp với cách hiểu khái niệm của HL7 FHIR Task. Hàng đợi và trạng thái trong bài là thiết kế cục bộ, không phải phép ánh xạ triển khai FHIR. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).

## 7. Bàn giao phải có xác nhận, không chỉ có thao tác bấm

Điểm dễ sai nhất là coi việc người dựng vé đã bấm chuyển là bằng chứng vé đã vào hàng đợi. Thực tế của bộ mô phỏng có hai sự kiện khác nhau:

- **Yêu cầu định tuyến được ghi nhận:** bên khởi tạo đã phát ra thao tác.
- **Hàng đợi xác nhận tiếp nhận:** bộ điều phối đã lưu được vé vào `q_2H6` với cùng mã và phiên bản nguồn.

Chỉ sự kiện thứ hai mới cho phép hiển thị `TRONG_HANG_DOI`. Nếu chỉ có sự kiện thứ nhất, giao diện phải thể hiện đang chờ xác nhận, không tự suy ra thành công.

### Các bất biến của bài tập

**Bất biến 1 – một lần định tuyến hợp lệ, một bản ghi hoạt động:** cùng `key_3P7` và cùng đầu vào không được tạo thêm vé hoạt động trong hàng đợi khi thao tác được lặp lại.

**Bất biến 2 – lặp thao tác không được tráo đầu vào:** nếu cùng khóa chống lặp nhưng khác phiên bản nguồn, hệ thống báo xung đột trong lớp thay vì coi đó là cùng yêu cầu.

**Bất biến 3 – một người giữ ở một phiên bản:** hai người cùng nhận vé không được cùng trở thành người giữ của một phiên bản vé.

**Bất biến 4 – quan hệ chốt tại lúc nhận:** sự kiện tiếp nhận giữ mã vé, phiên bản vé, dấu nguồn có phiên bản và mã hàng đợi tương ứng.

**Bất biến 5 – khép vé không sửa nguồn:** kết thúc việc rà soát chỉ cập nhật vé và nhật ký, không đổi đối tượng nguồn.

Vì vậy, thiết kế cần lưu được kết quả tiếp nhận trước khi phản hồi thành công, đồng thời kiểm tra phiên bản khi nhận hoặc chuyển người giữ. Đây là điều kiện để lịch sử mô phỏng không tự mâu thuẫn, không phải hướng dẫn tích hợp với hệ thống bên ngoài.

## 8. Sản phẩm mẫu: định tuyến trọn vẹn tình huống `scn_7Q2`

### 8.1. Dữ kiện cố định của lớp

Bộ mô phỏng cấp các mã sau, không kèm nội dung nguồn:

| Thành phần | Giá trị giả lập |
|---|---|
| Tình huống | `scn_7Q2` |
| Vé | `tkt_4M8` |
| Đối tượng | `obj_8N4` |
| Dấu nguồn được phép tham chiếu trong tình huống | `src_6V3@v2` |
| Dấu quan hệ tương ứng | `rel_9C5` |
| Tuyến và hàng đợi đích | `route_5D1` → `q_2H6` |
| Khóa chống lặp cho một lượt định tuyến | `key_3P7` |
| Vai trò dựng vé / nhận vé | `role_A` / `role_C` |

Bộ mô phỏng xác nhận `rel_9C5` nối đúng `obj_8N4` với `src_6V3@v2` trong `scn_7Q2`. Người học không được suy diễn thêm về vật thể mà những mã này đại diện.

### 8.2. Chuỗi nhịp quan sát được

| Nhịp giả lập | Quan sát | Trạng thái được phép hiển thị |
|---|---|---|
| `tick_A` | `role_A` dựng vé `rev_1`, gắn đủ các dấu | `NHAP_LOP` |
| `tick_B` | Bộ điều phối ghi nhận yêu cầu định tuyến | `CHO_KIEM_TRA_MA` |
| `tick_C` | Quan hệ đúng, quyền đúng; `q_2H6` xác nhận lưu vé | `TRONG_HANG_DOI` |
| `tick_D` | Thao tác ở `tick_B` được phát lại với cùng khóa, cùng đầu vào | Vẫn một vé trong hàng đợi; trả lại kết quả tiếp nhận cũ |
| `tick_E` | `role_C` nhận vé trên phiên bản hiện tại, bộ mô phỏng tăng phiên bản vé | `DANG_RA_SOAT_LOP` |
| `tick_F` | Bộ mô phỏng xuất hiện dấu nguồn `src_6V3@v3` | Vé đang giữ vẫn gắn `src_6V3@v2` |
| `tick_G` | `role_C` kết thúc kiểm tra việc định tuyến với đúng tham chiếu đã nhận | `DA_KHEP_VE_LOP` |

`tick_F` không cho phép âm thầm thay đầu vào của vé. Nếu giảng viên muốn tạo bài mới với `@v3`, bộ mô phỏng tạo vé kế tiếp có liên kết với `tkt_4M8`; không ghi lại lịch sử cũ như thể `@v3` đã có ở `tick_C`.

### 8.3. Điểm kiểm tra không quy đổi

Lớp dùng bốn tiêu chí, mỗi tiêu chí tối đa **1 điểm mô phỏng**:

1. Đúng tình huống và quan hệ nguồn.
2. Đúng phiên bản tham chiếu tại lúc tiếp nhận.
3. Đúng hàng đợi, có xác nhận và chỉ một bản ghi hoạt động khi phát lại.
4. Có người giữ hợp lệ và lịch sử khép vé đầy đủ.

Tổng tối đa là **4 điểm mô phỏng**. Không có tỷ giá, đơn vị tiền, ý nghĩa quyền lợi hay ý nghĩa ra quyết định thực tế. Điểm chỉ giúp giảng viên nhận ra thao tác định tuyến nào cần làm lại trong lớp.

### 8.4. Các nhánh lỗi độc lập

Các nhánh sau là biến thể riêng, không cộng vào chuỗi thành công ở trên:

| Biến thể | Cách bộ mô phỏng phản ứng | Dấu vết cần giữ |
|---|---|---|
| Mã nguồn tồn tại nhưng quan hệ khác `rel_9C5` | Đưa về `CAN_SUA_THAM_CHIEU`, không đưa vào hàng đợi | Mã vé, phiên bản vé, mã lỗi quan hệ |
| Gửi lại cùng `key_3P7` nhưng thay `@v2` bằng `@v3` | Báo xung đột đầu vào của khóa, không tạo bản ghi hàng đợi mới | Hai dấu phiên bản và kết quả xung đột, không có nội dung nguồn |
| Yêu cầu định tuyến đã phát ra nhưng chưa thấy xác nhận | Hiển thị chờ xác nhận; tra kết quả bằng chính khóa cũ | Trạng thái quan sát được của lần định tuyến ban đầu |
| Hai người nhận cùng một phiên bản vé | Chỉ một người giữ thành công; người còn lại thấy xung đột | Thứ tự sự kiện và phiên bản vé sau khi nhận |
| Quyền nhận vé đã bị thu lại trước thao tác nhận | Không cho nhận, giữ vé ở hàng đợi lớp | Vai trò, thao tác bị từ chối và nhịp giả lập |

Các phản ứng này chỉ kiểm tra tính nhất quán của mô hình lớp học, không gợi ý phương án xử lý bất kỳ vụ việc thực tế nào.

### 8.5. Sản phẩm đầu ra và điều kiện nghiệm thu của lớp

Để đọc được phiên bản vé trong chuỗi trên, bộ mô phỏng giữ `rev_1` khi tiếp nhận tại `tick_C`, tăng thành `rev_2` khi nhận giữ tại `tick_E`, rồi thành `rev_3` khi khép vé tại `tick_G`. Phát lại tại `tick_D` và việc xuất hiện dấu nguồn mới tại `tick_F` không tăng phiên bản vé. Đây là quy ước kiểm thử riêng của tình huống này.

Bảng sau là đầu ra giả lập mong đợi của một lượt hoàn tất trong lớp, không phải biểu mẫu gửi đi. Dữ liệu chỉ là siêu dữ liệu lớp học:

| Thành phần đầu ra | Kết quả của nhánh thành công | Sự kiện dùng để đối chiếu |
|---|---|---|
| Danh tính luồng | `scn_7Q2` / `tkt_4M8` / `obj_8N4` | Dựng vé tại `tick_A` và tiếp nhận tại `tick_C` giữ cùng mã |
| Tham chiếu đã nhận | `src_6V3@v2` / `rel_9C5` | Tiếp nhận `rev_1` tại `tick_C`; không đổi sang `@v3` ở `tick_F` |
| Đích tiếp nhận | `route_5D1` / `q_2H6` | Xác nhận của hàng đợi tại `tick_C`, không chỉ sự kiện phát ở `tick_B` |
| Chống lặp | `key_3P7`; một vé hoạt động ngay sau `tick_D` | Phát lại trả kết quả tiếp nhận cũ, không thêm vé hay phiên bản |
| Người giữ khi rà soát | `role_C` nhận trên `rev_1`, tạo `rev_2` | Sự kiện nhận tại `tick_E`; chỉ vai trò này giữ vé ở nhánh thành công |
| Kết thúc | `DA_KHEP_VE_LOP`, `rev_3`; không còn vé này đang chờ nhận | Sự kiện khép tại `tick_G`, liên kết lần nhận `rev_2` và tham chiếu `@v2` |
| Dấu nguồn sau khi khép | Vẫn `src_6V3@v2`; không có thao tác sửa nguồn | So sánh tham chiếu tại `tick_C` với sự kiện khép tại `tick_G` |
| Điểm kiểm tra thao tác | `4/4` điểm mô phỏng, không quy đổi | Cả bốn tiêu chí ở mục 8.3 có sự kiện tương ứng |

Bộ điều kiện nghiệm thu **Given–When–Then** dưới đây chỉ đánh giá bộ mô phỏng. Mỗi dòng được kiểm tra độc lập từ dữ kiện đã nêu, không ghép nhánh lỗi vào nhánh thành công:

| Mã kiểm tra | Given: đầu vào của lớp | When: thao tác trong lớp | Then: đầu ra bắt buộc |
|---|---|---|---|
| `chk_6N2` | `rev_1`, quan hệ `rel_9C5` đúng, quyền hiện tại đúng | `q_2H6` ghi xác nhận tiếp nhận tại `tick_C` | Hiển thị `TRONG_HANG_DOI`, chốt `src_6V3@v2`, một vé hoạt động |
| `chk_9B5` | Lần tiếp nhận với `key_3P7` đã thành công | Phát lại cùng khóa và cùng đầu vào | Trả lại kết quả cũ; không tăng số vé hoạt động hoặc phiên bản vé |
| `chk_2W8` | Khóa `key_3P7` đã gắn `src_6V3@v2` | Lặp khóa nhưng đổi đầu vào thành `src_6V3@v3` | Báo xung đột đầu vào, giữ kết quả cũ và không thêm vé |
| `chk_4R7` | Vé `rev_1` đang ở hàng đợi | Hai người cùng nhận `rev_1` với quyền hợp lệ | Chỉ một lần nhận tạo `rev_2`; lần dùng phiên bản cũ bị từ chối |
| `chk_8F3` | Người giữ hợp lệ đang có `rev_2`, tham chiếu `@v2` | Xuất hiện `@v3`, rồi người giữ khép với `rev_2` | Tạo `rev_3` đã khép, giữ `@v2`; không sửa nguồn hay lịch sử nhận |
| `chk_5J9` | Vé còn ở hàng đợi, quyền nhận hiện tại không còn | Vai trò đó thử nhận | Từ chối thao tác, giữ vé trong hàng đợi và ghi sự kiện từ chối |

### 8.6. Vì sao chọn các điểm thiết kế này?

1. **Tách phát yêu cầu khỏi xác nhận:** giao diện chỉ hiển thị thành công khi có sự kiện của `q_2H6`, nên mất phản hồi không bị diễn giải thành mất vé hay thành công giả.
2. **Chốt phiên bản tại lần tiếp nhận:** người đọc lại có thể đối chiếu cùng một đầu vào xuyên các nhịp; dấu nguồn mới không làm lịch sử cũ đổi nghĩa.
3. **Tách khóa chống lặp khỏi phiên bản vé:** khóa nhận diện một lượt định tuyến, còn phiên bản vé kiểm soát các thay đổi kế tiếp. Nhờ vậy phát lại đúng không bị coi là sửa vé, và sửa đầu vào không bị che thành phát lại.
4. **Tách nhận giữ khỏi quyền nhìn thấy:** quyền hiện tại và phiên bản vé cùng quyết định lần nhận; hàng đợi không có hai người giữ vì cùng nhìn thấy một bản cũ.

Nếu nhánh bị thiếu xác nhận, bộ mô phỏng giữ trạng thái chờ và đối chiếu chính khóa cũ. Nếu nhánh sai quan hệ hoặc khác đầu vào của khóa, kết quả phải là lỗi tương ứng trong mục 8.4, không phải sản phẩm thành công ở bảng trên. Không có bước chuyển vé ra ngoài lớp trong bất kỳ nhánh nào.

## 9. Nhật ký tối thiểu và cách đọc lại đường đi

Một lịch sử có ích phải trả lời được: vé nào, phiên bản nào, dấu nguồn nào, ai đóng vai trò gì, đã thực hiện thao tác nào, hệ thống quan sát kết quả gì và ở nhịp mô phỏng nào.

Nhật ký lớp học nên phân biệt:

- **Sự kiện thao tác:** phát yêu cầu định tuyến, nhận vé, khép vé.
- **Sự kiện kết quả:** tiếp nhận thành công, bị từ chối quyền, xung đột phiên bản.
- **Sự kiện quan hệ:** gắn lại tham chiếu ở một phiên bản vé mới, liên kết với vé kế tiếp.

Không sửa sự kiện thất bại thành thành công sau khi thử lại. Lần thành công là sự kiện mới. Không xóa sự kiện phát lại chỉ vì nó không tạo thêm vé; chính sự kiện đó chứng minh cơ chế chống lặp đang được kiểm tra.

Từ chuỗi `tick_A` đến `tick_G`, người quan sát phải tìm được sự kiện tại `tick_C` khẳng định hàng đợi đã nhận `src_6V3@v2`, và sự kiện tại `tick_E` xác định người giữ. Nếu chỉ thấy dòng cuối `DA_KHEP_VE_LOP`, chưa thể chứng minh quá trình định tuyến đúng.

Khái niệm ghi sự kiện để rà soát truy cập được mô tả trong [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Bài chỉ dùng sự phân biệt giữa hành động, chủ thể thao tác và kết quả quan sát; nhật ký mã mờ của lớp không phải bản ghi FHIR hay hướng dẫn triển khai hệ thống thật.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao làm bài tập mất giá trị | Sửa ở phạm vi lớp học |
|---|---|---|
| Dùng nhãn “đã chuyển” ngay khi phát thao tác | Nhầm ý định với xác nhận tiếp nhận | Tách trạng thái chờ xác nhận và đã vào hàng đợi |
| Chỉ lưu mã nguồn, bỏ phiên bản | Không dựng lại được đầu vào đã nhận | Lưu cặp mã nguồn và phiên bản trong sự kiện tiếp nhận |
| Chép nội dung nguồn vào ghi chú vé | Làm mất ranh giới siêu dữ liệu của bài | Chỉ dùng dấu tham chiếu do bộ mô phỏng cấp |
| Mỗi lần bấm lại sinh một vé hoạt động mới | Một tình huống chiếm nhiều chỗ trong hàng đợi | Giữ khóa chống lặp cho cùng một lượt định tuyến |
| Giữ khóa cũ nhưng thay đầu vào | Che lấp khác biệt giữa phát lại và sửa vé | Báo xung đột, sửa vé qua phiên bản mới có lịch sử |
| Ai thấy hàng đợi cũng nhận được vé | Quyền quan sát bị nhầm thành quyền thao tác | Kiểm tra quyền nhận trên đúng tình huống và phiên bản |
| Khép vé rồi sửa luôn đối tượng nguồn | Trộn nhiệm vụ điều phối với vòng đời nguồn | Khép vé chỉ thay đổi vé và nhật ký lớp |
| Diễn giải kết quả lớp thành kết luận ngoài lớp | Vượt phạm vi mô hình hóa | Chỉ mô tả chất lượng định tuyến nội bộ |

## Bài thực hành

Dùng các mã của `scn_7Q2`. Không thêm dữ liệu thật, tài liệu, địa chỉ liên hệ hoặc nội dung nguồn. Mỗi bài là một bản sao độc lập của tình huống gốc; đặt lại bộ mô phỏng trước khi làm, không dùng kết quả của bài trước làm đầu vào cho bài sau.

### Bài A (`ex_3K8`) – Thiếu xác nhận

Tại `tick_C`, người dựng vé chỉ quan sát được sự kiện phát thao tác; chưa thấy sự kiện hàng đợi tiếp nhận. Sang `tick_D`, người đó muốn thực hiện lại cùng thao tác.

Hãy xác định trạng thái được phép hiển thị, khóa cần giữ khi phát lại và quan sát nào đủ để xác nhận vé đã vào hàng đợi. Nêu vì sao không được tự tạo mã vé mới chỉ vì chưa thấy kết quả.

### Bài B (`ex_7H2`) – Hai người cùng nhận

Hai người đóng vai `role_C`, được phân biệt bằng `actor_8K1` và `actor_2V4`, cùng đọc `rev_1` của vé trong `TRONG_HANG_DOI`. `actor_8K1` nhận thành công, tạo `rev_2`; người kia vẫn thao tác với phiên bản cũ.

Hãy mô tả kết quả cho người thứ hai và các mã cần có trong nhật ký để chứng minh chỉ một người đang giữ vé. Không thay đổi dấu nguồn của vé để giải quyết xung đột này.

### Bài C (`ex_4V9`) – Dấu nguồn thay phiên bản

Giảng viên thêm `src_6V3@v3` sau khi vé với `@v2` đã được tiếp nhận. Hãy chỉ ra điều gì cần giữ nguyên trong lịch sử cũ và cách liên kết một vé tình huống kế tiếp mà không viết lại lần tiếp nhận trước.

### Bài D (`ex_8M5`) – Thiết kế kiểm tra tổng hợp khi giao lại vé

Bản sao độc lập này bắt đầu tại `tick_H`: vé `tkt_4M8`, `rev_2`, trạng thái `DANG_RA_SOAT_LOP`, dấu nguồn `src_6V3@v2`, người giữ `actor_8K1`. Tại `tick_J`, `role_D` ghi sự kiện giao lại cho `actor_2V4`, tạo `rev_3`; bộ mô phỏng xác nhận quyền cập nhật của `actor_8K1` đã hết. Tại `tick_K`, người cũ thử khép bằng `rev_2`. Tại `tick_L`, người mới có quyền hiện tại thử khép bằng `rev_3`. Cả hai thao tác đều chỉ nhắm tới vé trong lớp.

Tạo bảng đầu ra cho `tick_J`, `tick_K`, `tick_L`, gồm phiên bản trước/sau, người giữ được công nhận, kết quả thao tác và dấu nguồn sau thao tác. Viết thêm hai điều kiện Given–When–Then kiểm chứng việc từ chối người cũ và việc người mới khép thành công. Nêu rõ đối tượng nào không được sửa. Các nhịp chỉ xác định thứ tự giả lập, không có ý nghĩa thời hạn.

Khi tự đối chiếu bốn bài, tập trung vào các bất biến ở mục 7. Một câu trả lời đạt yêu cầu phải giữ được ranh giới lớp học, quan hệ nguồn có phiên bản, xác nhận hàng đợi, một người giữ và lịch sử không bị ghi đè.

<details>
<summary>Đáp án gợi ý Bài A–D</summary>

**Bài A (`ex_3K8`).** Giữ `CHO_KIEM_TRA_MA` cùng thông báo đang chờ xác nhận; phát lại dùng `key_3P7`, cùng vé và `src_6V3@v2`. Chỉ xác nhận lưu từ `q_2H6` cho đúng vé, phiên bản và tham chiếu mới đủ để hiển thị `TRONG_HANG_DOI`. Nếu lần trước đã tiếp nhận, lần phát lại trả kết quả đó. Không tạo vé mới vì chưa thấy phản hồi không chứng minh lần cũ thất bại; tạo mới có thể làm xuất hiện hai vé hoạt động cho cùng lượt định tuyến.

**Bài B (`ex_7H2`).** `actor_2V4` nhận kết quả xung đột phiên bản, không trở thành người giữ và không làm tăng `rev_2`. Nhật ký giữ `scn_7Q2`, `tkt_4M8`, `q_2H6`, mã từng người thao tác, `role_C`, thao tác nhận, phiên bản yêu cầu `rev_1`, phiên bản hiện tại `rev_2`, kết quả từng lần và nhịp giả lập do bộ mô phỏng cấp. Sự kiện thành công chỉ ra `actor_8K1` là người giữ. Dấu `src_6V3@v2` vẫn giữ nguyên vì xung đột nằm ở người giữ/phiên bản vé, không phải ở nguồn.

**Bài C (`ex_4V9`).** Giữ nguyên sự kiện tiếp nhận cũ gồm `tkt_4M8`, `rev_1`, `src_6V3@v2`, `rel_9C5`, `q_2H6` và nhịp tiếp nhận. Với bài mới do giảng viên khởi tạo, bộ mô phỏng cấp vé mờ mới, chẳng hạn `tkt_9R2`, tham chiếu `src_6V3@v3` cùng dấu quan hệ mới được xác nhận, và liên kết vé trước là `tkt_4M8`. Không tái dùng `key_3P7` để tráo đầu vào; lần định tuyến mới có khóa do bộ mô phỏng cấp. Nhờ tách hai vé, cả lịch sử cũ lẫn nhánh mới đều có thể đọc lại mà không giả vờ rằng `@v3` đã được nhận từ trước.

**Bài D (`ex_8M5`).** Bảng kết quả mong đợi:

| Nhịp | Phiên bản trước → sau | Người giữ được công nhận | Kết quả | Dấu nguồn |
|---|---|---|---|---|
| `tick_J` | `rev_2` → `rev_3` | `actor_2V4` | Giao lại thành công; vẫn `DANG_RA_SOAT_LOP` | `src_6V3@v2` |
| `tick_K` | `rev_3` → `rev_3` | `actor_2V4` | Từ chối người cũ: quyền hết và đầu vào `rev_2` lỗi thời | `src_6V3@v2` |
| `tick_L` | `rev_3` → `rev_4` | `actor_2V4` là người khép hợp lệ | Thành công, `DA_KHEP_VE_LOP` | `src_6V3@v2` |

- **Given** quyền cập nhật của `actor_8K1` đã hết, vé hiện tại là `rev_3`; **When** người đó khép bằng `rev_2`; **Then** từ chối, giữ `rev_3`, giữ người nhận mới và ghi sự kiện thất bại. Chỉ tải lại phiên bản mới không làm quyền đã hết có hiệu lực trở lại.
- **Given** `actor_2V4` là người giữ có quyền hiện tại của `rev_3`; **When** người đó khép bằng đúng `rev_3`; **Then** tạo `rev_4` đã khép, ghi sự kiện thành công riêng và không sửa nguồn hay sự kiện trước.

Các đối tượng nguồn, dấu nguồn đã chốt và nhật ký cũ không được sửa. Việc đổi người giữ chỉ tác động vé qua sự kiện mới, nên lần thất bại ở `tick_K` vẫn tồn tại để giải thích vì sao chỉ một người khép thành công.

</details>

## Câu hỏi tự kiểm tra

1. Một vé ở `DA_KHEP_VE_LOP` cho phép kết luận gì, và không cho phép suy ra điều gì về đối tượng nguồn?
2. Vì sao có một mã nguồn không trống vẫn chưa đủ để chấp nhận tham chiếu trong tình huống?
3. Phiên bản vé khác phiên bản nguồn ở điểm nào? Một lần nhận giữ thành công có bắt buộc đổi cả hai không?
4. Hai sự kiện nhật ký mô tả hai lần bấm nhưng chỉ có một vé hoạt động có phải luôn là dữ liệu trùng sai không? Vì sao?
5. Vì sao điểm nhìn “nguồn này hình thành từ đâu” và “ai thao tác với vé” cần được phân biệt khi đọc lại chuỗi sự kiện?
6. Nếu người giữ vẫn có mã vai trò cũ nhưng quyền hiện tại đã hết, việc biết đúng phiên bản vé có đủ để khép vé không?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Chỉ kết luận rằng việc rà soát định tuyến của vé trong lớp đã khép, nếu có chuỗi sự kiện hợp lệ. Không suy ra đối tượng nguồn đã được sửa hay một yêu cầu ngoài lớp đã được chấp nhận, vì vòng đời vé tách khỏi vòng đời nguồn.
2. Cần kiểm tra thêm đúng tình huống, đúng quan hệ với đối tượng và đúng phiên bản đã chốt. Mã tồn tại nhưng thuộc quan hệ khác vẫn có thể dẫn người rà soát đến sai đầu vào của bài tập.
3. Phiên bản vé nhận diện mốc điều phối cần kiểm soát xung đột; phiên bản nguồn nhận diện đầu vào được tham chiếu. Nhận giữ có thể tăng phiên bản vé mà giữ nguyên nguồn, như `rev_1` → `rev_2` vẫn tham chiếu `src_6V3@v2`.
4. Không. Nhật ký ghi cả thao tác ban đầu lẫn phát lại, còn hàng đợi chỉ giữ một vé hoạt động cho cùng khóa và đầu vào. Cần xem kết quả từng sự kiện thay vì xóa bản ghi chỉ vì chúng cùng mã vé.
5. Điểm nhìn nguồn gốc giải thích đầu vào/phiên bản; điểm nhìn sự kiện giải thích chủ thể, thao tác và kết quả quan sát. Chúng có liên quan nhưng không thay nhau chứng minh rằng đã nhận đúng phiên bản và đúng người giữ.
6. Không. Quyền hiện tại và phiên bản đúng là hai điều kiện độc lập. Biết đúng mã không cấp lại quyền; bộ mô phỏng từ chối thao tác và giữ sự kiện từ chối trong lịch sử.

</details>

## Checklist trước khi xuất bản

- [ ] Tiêu đề được đọc trong phạm vi lớp học; không có người nhận hoặc bước chuyển vé ra ngoài lớp.
- [ ] Mọi mã tình huống, vé, nguồn và tác nhân đều là mã mờ; không có dữ liệu thật hoặc nội dung nguồn.
- [ ] Phân biệt được vé điều phối với hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả mà không mở các đối tượng nguồn.
- [ ] Mỗi lần tiếp nhận có tình huống, quan hệ, phiên bản nguồn và hàng đợi nhất quán.
- [ ] Giao diện chỉ hiện `TRONG_HANG_DOI` khi có xác nhận của hàng đợi, không dựa riêng vào sự kiện phát thao tác.
- [ ] Phát lại cùng khóa/cùng đầu vào không sinh thêm vé; cùng khóa/khác đầu vào tạo xung đột có dấu vết.
- [ ] Nhận giữ hoặc giao lại kiểm tra quyền hiện tại và phiên bản vé; mỗi phiên bản chỉ có một người giữ.
- [ ] Dấu nguồn mới không ghi đè tham chiếu đã nhận; khép vé không sửa nguồn hoặc sự kiện cũ.
- [ ] Bốn bài thực hành được đặt lại độc lập, có đầu ra và đáp án đối chiếu; sáu câu hỏi có đáp án ẩn tương ứng.
- [ ] Chỉ dùng nhịp giả lập và điểm không quy đổi; ba nguồn cuối bài chỉ hỗ trợ khái niệm, không làm thành quy trình thật.

## Tổng kết

“Gửi” trong phạm vi bài là định tuyến một vé giả lập vào hàng đợi rà soát nội bộ có xác nhận. “Bằng chứng nguồn” chỉ là dấu tham chiếu có phiên bản. “Hoàn tất” chỉ là khép việc rà soát định tuyến trong lớp. Không bước nào trong bài tác động đến người bệnh, cơ sở y tế hoặc tổ chức bên ngoài.

## Tài liệu tham khảo

Ba tài liệu chính thức dưới đây được dùng giới hạn ở khái niệm, không dùng làm hướng dẫn quy trình ngoài lớp. Các quy tắc mã mờ, nhịp, vai trò và điểm là thiết kế học tập riêng, không phải yêu cầu tuân thủ FHIR:

- [HL7 FHIR R4 – Task](https://hl7.org/fhir/R4/task.html): khái niệm theo dõi một nhiệm vụ và trạng thái của nhiệm vụ. Các mã trạng thái và vai trò trong bài là quy ước học tập riêng.
- [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): khái niệm nguồn gốc và mối liên hệ với phiên bản tài nguyên, cùng sự phân biệt với ghi nhận sự kiện. Bài chỉ tham chiếu dấu nguồn giả lập, không áp dụng chuẩn trao đổi dữ liệu.
- [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu khái niệm ghi sự kiện, chủ thể thao tác và kết quả nhằm đọc lại dấu vết truy cập; không sử dụng cấu trúc trao đổi hay nội dung nhật ký thực tế.
