# Tiếp nhận hoặc từ chối mẫu theo tiêu chí do phòng xét nghiệm quản lý

> **Trọng tâm bài học:** Quản trị trung thực một quyết định đã được nguồn cung cấp bằng cách tách mã quyết định khỏi tình trạng ghi nhận, hàng đợi và lịch sử đính chính. **Nguyên tắc cốt lõi:** Chỉ ghi nhận đúng nguồn, tham chiếu, phiên bản và quyền; thiếu căn cứ hành chính không cho phép đổi mã nguồn, còn một mã nhận hoặc từ chối không tự tạo kết quả hay giao dịch tiền.

## Mục tiêu học tập

- Phân biệt mã quyết định đầu vào, tình trạng bản ghi và trạng thái công việc trên cùng một dòng dữ liệu.
- Thiết kế quan hệ tham chiếu và chuỗi phiên bản để tái dựng được bản hiện hành lẫn bản cũ mà không diễn giải nội dung quyết định.
- Lập ma trận quyền nhập, đối chiếu, duyệt đính chính, xem lịch sử và đối soát tại thời điểm thao tác.
- Xử lý gửi lặp, tham chiếu chưa rõ và xung đột cập nhật bằng ngoại lệ có chủ, hạn và bằng chứng đóng.
- Kiểm chứng số quyết định hiện hành, số phiên bản nguồn và số tiền từng bên, chứng minh thay mã trong sổ không tự thay sổ tài chính.

> **Phạm vi bài học:** Bài này thuộc `BUSINESS_DOMAIN_HEALTHCARE`, mô phỏng việc quản trị **bản ghi quyết định đã có sẵn**, không hướng dẫn đưa ra quyết định nhận hoặc từ chối đối tượng thực. Toàn bộ ví dụ dùng **thẻ giấy phi sinh học**, mã quyết định giả lập và mã phiên bản bộ quy tắc không chứa nội dung tiêu chí. Người học chỉ tổ chức dữ liệu, phân quyền, hàng đợi hành chính, đính chính và đối soát. Không suy ra tiêu chí chuyên môn từ mã, không mô tả thao tác hay thông số áp dụng cho mẫu thực, không hướng dẫn xét nghiệm, chẩn đoán hoặc điều trị.

Trong tên bài, “theo tiêu chí do phòng xét nghiệm quản lý” thể hiện ranh giới trách nhiệm: đơn vị sở hữu quyết định chịu trách nhiệm về đầu vào quyết định; chức năng được thiết kế trong bài chỉ lưu giữ và phân phối đúng bản ghi được phép sử dụng. `RULE-DEMO-V03` là một nhãn phiên bản giả lập, không phải một bộ tiêu chí để người học áp dụng.

## 1. Bối cảnh và ranh giới quản trị

Một màn hình danh sách chỉ có cột “nhận/từ chối” dễ che khuất những câu hỏi quan trọng:

- Quyết định nào được cung cấp bởi nguồn nào và ai có quyền ghi nhận?
- Đây là quyết định hiện hành hay một phiên bản đã được đính chính?
- Bản ghi liên quan tới hồ sơ, lịch, lượt và chỉ định nào? Các quan hệ đó đã được xác nhận ở phiên bản nào?
- Dòng đang chờ làm rõ thiếu dữ liệu hành chính gì? Ai chịu trách nhiệm xử lý?
- Một lần nhập lại có tạo thêm bản ghi, thêm công việc hoặc làm thay đổi số liệu đối soát không?
- Việc xuất hiện mã từ chối có bị hiểu nhầm thành quyền tự hủy chỉ định hoặc tự hoàn tiền không?

Mục tiêu của mô hình là trả lời các câu hỏi này mà **không diễn giải căn cứ chuyên môn của quyết định**. Các mục tiêu cụ thể được đặt riêng ở đầu bài.

Kiến thức BA nền tảng như xác định bên liên quan, mô hình quy trình, quy tắc nghiệp vụ và tiêu chí chấp nhận được học ở `BUSINESS_ANALYSIS`. Bài này áp dụng các khái niệm đó cho một sổ quyết định mô phỏng trong chuỗi vận hành từ lịch, tiếp nhận, lượt, chỉ định, kết quả tới viện phí/bảo hiểm.

## 2. Tách các đối tượng trước khi thiết kế trạng thái

Các mã dưới đây đều là dữ liệu giả lập, không nhận diện người thật.

| Đối tượng | Vai trò trong bài | Không được suy ra chỉ từ quyết định đầu vào |
|---|---|---|
| Hồ sơ `HS-DEMO-01` | Điểm tham chiếu hành chính tới một hồ sơ mô phỏng | Không xác nhận lại danh tính, không tự hợp nhất hai hồ sơ |
| Lịch `LICH-DEMO-01` | Liên kết kế hoạch đã có | Không chứng minh một lượt đã diễn ra; không tự hủy lịch trùng |
| Lượt `LUOT-DEMO-01` | Ngữ cảnh vận hành của một lần tương tác mô phỏng | Không tự kết thúc lượt khi có mã quyết định |
| Chỉ định `CD-DEMO-21` | Đối tượng nghiệp vụ được bản ghi quyết định tham chiếu | Không tự chuyển sang hoàn thành hoặc hủy |
| Thẻ giấy `GIAY-DEMO-21` | Đạo cụ phi sinh học để phân biệt các dòng dữ liệu bài tập | Không đại diện cho đặc tính hay tình trạng của mẫu thực |
| Bản ghi quyết định `QD-DEMO-21` | Lưu mã quyết định do đầu vào cung cấp, nguồn và phiên bản | Không chứa hướng dẫn ra quyết định mới |
| Kết quả `KQ-DEMO-*` | Miền dữ liệu riêng, nếu tình huống có sẵn | Không được tạo, sửa, xóa hoặc công bố chỉ từ mã quyết định |
| Chứng từ `CT-DEMO-*` | Miền ghi nhận nghĩa vụ tài chính và các bút toán được phép | Không tự sinh thu, hoàn, giảm trừ hoặc chuyển trách nhiệm chi trả |

Ví dụ, cùng một hồ sơ có thể xuất hiện ở nhiều lịch và nhiều lượt. Chỉ dùng mã hồ sơ để liên kết quyết định sẽ không chỉ ra được bản ghi thuộc chỉ định nào. Ngược lại, việc tìm được chỉ định cũng không cho phép ghi đè quan hệ hồ sơ hoặc lượt nếu phiên bản tham chiếu đang mâu thuẫn.

Một bài thiết kế đạt yêu cầu phải phân biệt được ba loại “trùng”:

- **Trùng thông điệp nhập:** cùng một sự kiện nguồn được gửi lại, không phải quyết định mới.
- **Trùng lịch:** vấn đề của miền lịch; sổ quyết định chỉ nêu cảnh báo hoặc chuyển việc hành chính nếu có liên kết cần làm rõ.
- **Nghi trùng hồ sơ:** cần quy trình xem xét và phê duyệt riêng. Không lấy mã quyết định làm căn cứ tự hợp nhất hồ sơ.

## 3. Hai trục độc lập: giá trị quyết định và tình trạng ghi nhận

### 3.1. Giá trị do đầu vào cung cấp

Bài tập quy ước hai mã giả lập:

| Mã nguyên gốc | Nhãn hiển thị trong bài tập | Cách sử dụng |
|---|---|---|
| `DEMO-A` | Nhận | Chép đúng từ bản đầu vào đã được cung cấp |
| `DEMO-R` | Từ chối | Chép đúng từ bản đầu vào đã được cung cấp |

Hai mã chỉ biểu diễn quyết định có sẵn trong tình huống. Người học không được xây dựng điều kiện để chọn `DEMO-A` hay `DEMO-R`. Khi đầu vào thiếu mã hoặc có mã ngoài danh sách mô phỏng, đưa **bản ghi dữ liệu** vào hàng đợi hành chính; không tự gán `DEMO-R`.

### 3.2. Tình trạng quản trị bản ghi

| Tình trạng | Ý nghĩa hành chính | Ảnh hưởng tới quyết định nguồn |
|---|---|---|
| `CHO_DOI_CHIEU` | Đã có thông tin nhập nhưng chưa đủ điều kiện quản trị để ghi nhận chính thức | Không sửa giá trị nguồn |
| `CHO_LAM_RO` | Thiếu hoặc mâu thuẫn tham chiếu, quyền hay phiên bản tài liệu đầu vào | Không đồng nghĩa với “từ chối” |
| `DA_GHI_NHAN` | Đã lưu đúng phiên bản đầu vào được phép ghi nhận | Hiển thị đúng mã đã được cung cấp |
| `DA_DUOC_DINH_CHINH` | Phiên bản lịch sử đã có phiên bản thay thế hợp lệ | Giữ nguyên nội dung cũ, dẫn tới phiên bản thay thế |

Một dòng có thể vừa có `sourceDecisionCode: DEMO-A`, vừa có `recordState: CHO_LAM_RO`. Hai giá trị không mâu thuẫn: nguồn đã cung cấp mã, nhưng sổ chưa xác lập được tham chiếu hành chính hợp lệ để đưa dòng đó vào danh sách hiện hành.

Không dùng màu đỏ hoặc nhãn “từ chối” cho `CHO_LAM_RO`. Cách trình bày đó khiến người xem nhầm vấn đề nhập liệu với nội dung quyết định.

## 4. Dữ liệu tối thiểu của sổ quyết định

Các trường sau là **đề xuất thiết kế cho bài tập**, không phải biểu mẫu bắt buộc hay chuẩn nghiệp vụ thực tế.

| Nhóm | Trường gợi ý | Ý nghĩa |
|---|---|---|
| Nhận diện dòng | `recordId`, `recordVersion` | Nhận diện bản ghi nội bộ và phiên bản lưu |
| Nguồn đầu vào | `sourceEventId`, `sourceDecisionId`, `sourceDecisionVersion`, `sourceAuthorityId` | Phân biệt sự kiện gửi lại, quyết định và nguồn chịu trách nhiệm |
| Quyết định nguyên gốc | `sourceDecisionCode`, `ruleSetVersionId` | Lưu mã có sẵn và nhãn phiên bản bộ quy tắc dạng không diễn giải |
| Tham chiếu | `paperCardId`, `profileRef`, `appointmentRef`, `encounterRef`, `orderRef`, `referenceVersion` | Liên kết đúng ngữ cảnh ở phiên bản đã xác nhận |
| Quản trị | `recordState`, `administrativeReasonCode`, `queueOwner`, `dueAt` | Cho biết việc hành chính còn phải làm và ai chịu trách nhiệm |
| Đính chính | `replacesRecordVersion`, `correctionRequestId`, `approvalRef` | Nối lịch sử và bằng chứng phê duyệt đính chính |
| Lưu vết | `sourceIssuedAt`, `recordedAt`, `recordedBy`, `correlationId` | Phân biệt thời điểm nguồn phát hành và thời điểm sổ ghi nhận |

`ruleSetVersionId` chỉ cho biết nguồn nói đã dùng nhãn phiên bản nào. Sổ không phân tích nội dung, không tự đổi sang “phiên bản mới nhất” và không áp một nhãn mới lên quyết định cũ. Nếu nguồn sửa nhãn này, phải tiếp nhận một bản đính chính có thể truy vết.

`administrativeReasonCode` giải thích vấn đề của **bản ghi dữ liệu**, chẳng hạn:

- `HC-01`: thiếu tham chiếu nguồn đã được cấp quyền;
- `HC-02`: phiên bản liên kết hành chính chưa khớp;
- `HC-03`: sự kiện nhập lại có nội dung khác sự kiện đã lưu;
- `HC-04`: đang chờ phê duyệt yêu cầu đính chính.

Đây không phải các lý do quyết định nhận hoặc từ chối đối tượng thực. Không dùng ô ghi chú tự do để nhập nội dung chuyên môn nằm ngoài phạm vi bài.

Ví dụ một bản ghi giả lập:

```json
{
  "recordId": "SO-QD-21",
  "recordVersion": 1,
  "sourceEventId": "EV-DEMO-21-1",
  "sourceDecisionId": "QD-DEMO-21",
  "sourceDecisionVersion": 1,
  "sourceAuthorityId": "DONVI-DEMO-01",
  "sourceDecisionCode": "DEMO-A",
  "ruleSetVersionId": "RULE-DEMO-V03",
  "paperCardId": "GIAY-DEMO-21",
  "profileRef": "HS-DEMO-01",
  "appointmentRef": "LICH-DEMO-01",
  "encounterRef": "LUOT-DEMO-01",
  "orderRef": "CD-DEMO-21",
  "referenceVersion": "LK-DEMO-07",
  "recordState": "DA_GHI_NHAN",
  "replacesRecordVersion": null,
  "approvalRef": "PN-DEMO-21"
}
```

Bản ghi không chứa dữ liệu về tác nhân, vật liệu, thao tác, thông số hay nội dung xét nghiệm. Giá trị `DEMO-A` là dữ kiện được đề bài cho trước.

## 5. Quyền và trách nhiệm phải đi cùng từng thao tác

Các vai trò sau là vai trò của **hệ thống mô phỏng**.

| Vai trò | Được làm | Không được làm |
|---|---|---|
| Người nhập bản ghi | Nhập đúng tài liệu đầu vào được giao; lưu nháp; đưa vướng mắc vào hàng đợi | Tự đổi `DEMO-A` thành `DEMO-R` hoặc ngược lại; xóa lịch sử |
| Người đối chiếu hành chính | Kiểm tra quyền nguồn, mã tham chiếu, phiên bản và bản trùng; nêu yêu cầu làm rõ | Diễn giải căn cứ quyết định hoặc bổ sung tiêu chí chuyên môn |
| Người phê duyệt đính chính | Duyệt yêu cầu trong phạm vi được phân công; xác nhận tài liệu thay thế và liên kết lịch sử | Tạo ra quyết định mới thay cho nguồn; phê duyệt ngoài phạm vi quyền |
| Chủ hàng đợi | Phân công việc, theo dõi hạn hành chính, ghi nhận kết quả giải quyết | Cho qua dòng chưa rõ chỉ vì hết hạn xử lý |
| Người xem phục vụ phối hợp | Xem đúng tập tham chiếu, nhãn hiện hành và trạng thái được cấp quyền | Xem mọi hồ sơ hoặc nội dung lịch sử ngoài phạm vi nhiệm vụ |
| Người đối soát tài chính | Xem mã liên kết cần thiết; đối chiếu chứng từ được phép truy cập | Coi quyết định là chứng từ thu, hoàn hay xác nhận bên chi trả |
| Người kiểm tra lưu vết | Tra cứu sự kiện và phê duyệt trong phạm vi kiểm tra | Sửa nội dung gốc hoặc sử dụng quyền kiểm tra để sửa quyết định |

Trong bài tập, người tạo yêu cầu đính chính và người duyệt là hai người khác nhau. Quyền xem dữ liệu không bao hàm quyền duyệt; quyền quản trị tài khoản cũng không bao hàm quyền thay đổi quyết định nguồn.

Quyền cần được kiểm tra khi thực hiện thao tác, không chỉ khi mở màn hình. Ví dụ, người dùng mở yêu cầu lúc còn quyền nhưng sau đó quyền đã bị thu hồi thì không được hoàn tất phê duyệt bằng phiên màn hình cũ. Hệ thống phải trả về kết quả hành chính rõ ràng và lưu lần thao tác bị chặn theo chính sách mô phỏng.

## 6. Luồng quản trị một bản ghi

```mermaid
flowchart TD
    A["Nhận bộ dữ liệu quyết định giả lập đã cho sẵn"] --> B["Đối chiếu quyền nguồn và tham chiếu hành chính"]
    B --> C{"Có vướng mắc quản trị dữ liệu?"}
    C -->|Có| D["Hàng đợi làm rõ có chủ sở hữu"]
    D --> E["Nhận tài liệu bổ sung hoặc đính chính được phép"]
    E --> B
    C -->|Không| F["Ghi nhận đúng mã và phiên bản đầu vào"]
    F --> G["Hiển thị bản hiện hành theo quyền"]
    F --> H["Lưu sự kiện audit và số liệu đối soát"]
    F --> I{"Có yêu cầu đính chính sau đó?"}
    I -->|Có| J["Đối chiếu tài liệu thay thế và phê duyệt"]
    J --> K["Tạo phiên bản mới và nối bản cũ"]
    K --> G
    K --> H
```

Các bước trên chỉ xử lý thông tin. Không có nhánh ra quyết định dựa trên đặc tính của đối tượng thực.

### Bước 1: Ghi nhận lần nhập và nguồn

Giữ `sourceEventId` để nhận biết một lần gửi lại. Chưa xác định được nguồn có quyền thì chỉ tạo mục chờ quản trị, không quảng bá nó thành bản ghi chính thức cho các bên khác.

### Bước 2: Đối chiếu dữ liệu hành chính

Đối chiếu các mã tham chiếu và phiên bản liên kết với ngữ cảnh đã được cung cấp cho bài tập. Nếu có hai liên kết khả dĩ, không chọn liên kết theo suy đoán. Giao việc cho chủ hàng đợi và ghi rõ cần bổ sung trường hoặc tài liệu nào.

### Bước 3: Lưu bản ghi chính thức

Lưu đúng mã quyết định nguồn. Sự kiện lưu thành công phải có người thực hiện, thời điểm, nguồn đầu vào và phiên bản tham chiếu. Giao diện trả lại mã bản ghi để người dùng biết lần ghi nào đã thành công.

### Bước 4: Hiển thị và phân phối thông tin

Danh sách tác nghiệp mặc định hiển thị bản hiện hành đã ghi nhận. Người có quyền tra cứu lịch sử có thể thấy bản cũ và đường dẫn đính chính. Thông báo phối hợp chỉ mang thông tin cần thiết, như mã chỉ định giả lập, phiên bản mới và việc hành chính cần xem lại.

Không diễn đạt thông báo thành lệnh thực hiện công việc chuyên môn. Không tự cập nhật trạng thái miền kết quả, lịch, lượt hoặc tài chính.

### Bước 5: Đính chính bằng phiên bản mới

Một đính chính phải có tài liệu đầu vào thay thế, lý do hành chính của yêu cầu, người đề nghị, người duyệt và liên kết tới bản trước. Nếu thay đổi mã quyết định, mã mới phải được cung cấp sẵn bởi nguồn được phép; người duyệt chỉ xác nhận việc ghi nhận bản thay thế, không chọn giá trị thay nguồn.

Không sửa trực tiếp dòng lịch sử. Chỉ định bản mới là hiện hành và đánh dấu bản cũ `DA_DUOC_DINH_CHINH` trong cùng một thay đổi nhất quán. Nếu không ghi được cả liên kết lịch sử lẫn trạng thái hiện hành thì chưa báo đính chính thành công.

## 7. Sản phẩm mẫu: ba thẻ giấy, một sổ quyết định

### 7.1. Dữ kiện cố định

Bàn mô phỏng có ba thẻ giấy phi sinh học `GIAY-DEMO-21`, `GIAY-DEMO-22`, `GIAY-DEMO-23`. Không có mẫu thực và không có thông tin để đưa ra quyết định chuyên môn. Mọi dòng cùng thuộc hồ sơ `HS-DEMO-01`, lịch `LICH-DEMO-01`, lượt `LUOT-DEMO-01`; mỗi dòng có một chỉ định giả lập riêng.

Nguồn `DONVI-DEMO-01` cung cấp sẵn bảng sau, kèm tài liệu cho phép ghi nhận:

| Quyết định nguồn | Phiên bản nguồn | Thẻ giấy | Chỉ định | Mã được cho sẵn | Nhãn bộ quy tắc | Phiên bản liên kết |
|---|---:|---|---|---|---|---|
| `QD-DEMO-21` | 1 | `GIAY-DEMO-21` | `CD-DEMO-21` | `DEMO-A` | `RULE-DEMO-V03` | `LK-DEMO-07` |
| `QD-DEMO-22` | 1 | `GIAY-DEMO-22` | `CD-DEMO-22` | `DEMO-R` | `RULE-DEMO-V03` | `LK-DEMO-07` |
| `QD-DEMO-23` | 1 | `GIAY-DEMO-23` | `CD-DEMO-23` | `DEMO-A` | `RULE-DEMO-V03` | `LK-DEMO-06` |

Bảng tham chiếu hành chính của bài tập cho biết ba chỉ định phải liên kết bằng `LK-DEMO-07`. Bài tập không cung cấp lý do chuyên môn cho bất kỳ mã quyết định nào và không yêu cầu người học tìm lý do đó.

### 7.2. Lần ghi nhận ban đầu

- Dòng 21 có đủ quyền nguồn và liên kết khớp: lưu `DA_GHI_NHAN`, mã `DEMO-A`.
- Dòng 22 có đủ quyền nguồn và liên kết khớp: lưu `DA_GHI_NHAN`, mã `DEMO-R`. Không thêm lệnh hủy chỉ định hay hoàn tiền.
- Dòng 23 có liên kết phiên bản chưa khớp: đưa `CHO_LAM_RO`, lý do `HC-02`, giao chủ hàng đợi `HC-DEMO-01`. Vẫn bảo toàn mã `DEMO-A` được cung cấp nhưng không tính dòng này vào bản hiện hành đã ghi nhận.

Số lượng lúc này:

| Chỉ số | Số dòng |
|---|---:|
| Quyết định hiện hành đã ghi nhận có mã `DEMO-A` | 1 |
| Quyết định hiện hành đã ghi nhận có mã `DEMO-R` | 1 |
| Mục chờ làm rõ hành chính | 1 |

Ba số không phải báo cáo hoạt động chuyên môn. Đây là báo cáo quản trị dữ liệu của bài tập.

### 7.3. Sự kiện bị gửi lại

Nguồn gửi lại `EV-DEMO-21-1` với nội dung giống hệt bản đã lưu. Sổ nhận diện đây là lần lặp của cùng sự kiện, trả lại tham chiếu `SO-QD-21` và không tạo thêm một quyết định hiện hành.

Nếu vẫn dùng `EV-DEMO-21-1` nhưng nội dung khác, sổ không ghi đè. Tạo ngoại lệ `HC-03`, giữ nguyên bản đã ghi nhận và chờ tài liệu nguồn làm rõ. Bản gửi lặp không được làm tăng số quyết định, tăng số hàng đợi tác nghiệp trùng hoặc sinh bút toán tài chính.

### 7.4. Làm rõ dòng 23

Nguồn cung cấp sẵn `QD-DEMO-23`, phiên bản 2, thay thế phiên bản 1; mã vẫn là `DEMO-A`, liên kết được cung cấp là `LK-DEMO-07`. Sau đối chiếu và phê duyệt hành chính, sổ lưu phiên bản 2 làm hiện hành. Phiên bản nguồn 1 và lịch sử chờ làm rõ được giữ lại.

Kết quả hiện hành đã ghi nhận: hai dòng `DEMO-A`, một dòng `DEMO-R`, không còn mục chờ làm rõ của tình huống này. Không phát sinh kết quả xét nghiệm hoặc thay đổi chỉ định từ thao tác dữ liệu đó.

### 7.5. Đính chính dòng 22

Sau đó, nguồn cung cấp sẵn `QD-DEMO-22`, phiên bản 2, mã `DEMO-A`, nhãn `RULE-DEMO-V03`, liên kết `LK-DEMO-07`, cùng tài liệu chỉ rõ thay thế phiên bản 1. Đây là dữ kiện mới do đề bài cho trước, không phải kết luận do người học suy ra.

Người nhập tạo yêu cầu `DC-DEMO-22`; người khác có quyền duyệt xác nhận việc ghi nhận tài liệu thay thế. Sổ tạo phiên bản mới và giữ bản `DEMO-R` cũ ở lịch sử. Nếu người duyệt không còn quyền hoặc phiên bản đích đã đổi, yêu cầu quay lại hàng đợi hành chính, không thực hiện ghi đè.

Sau khi yêu cầu được duyệt hợp lệ, số liệu là:

- Ba quyết định hiện hành đã ghi nhận: cả ba có mã `DEMO-A`.
- Không có quyết định hiện hành mã `DEMO-R`.
- Có năm phiên bản quyết định nguồn được bảo toàn: `21/v1`, `22/v1`, `22/v2`, `23/v1`, `23/v2`.
- Lịch sử vẫn có một phiên bản mang mã `DEMO-R`, nhưng không được cộng vào chỉ số hiện hành.

Vì vậy, đếm tổng dòng lịch sử rồi gọi đó là “số quyết định hiện hành” sẽ cho kết quả sai. Báo cáo phải nói rõ đếm quyết định, phiên bản hay mục hàng đợi.

### 7.6. Biên bản đầu ra hoàn chỉnh của ca

Chốt biên bản `BB-DEMO-06` **sau** khi việc làm rõ dòng 23 và phê duyệt `DC-DEMO-22` đã được ghi thành công. Bằng chứng đầu vào gồm bảng nguồn, tham chiếu `LK-DEMO-07`, tài liệu cho phép ghi nhận và các phê duyệt của đúng người có quyền. Biên bản này dành cho vai trò đối soát được cấp đủ phạm vi; không phải danh sách xuất chung cho mọi người xem.

| Dòng | Phiên bản quyết định nguồn hiện hành đã ghi nhận | Mã nguyên gốc / nhãn bộ quy tắc | Tham chiếu đã đối chiếu | Trạng thái và bằng chứng lịch sử |
|---|---|---|---|---|
| 21 | `QD-DEMO-21/v1` | `DEMO-A / RULE-DEMO-V03` | `GIAY-DEMO-21 → CD-DEMO-21`, `LK-DEMO-07` | `DA_GHI_NHAN`; bản gửi lặp cùng `EV-DEMO-21-1` dẫn về `SO-QD-21`, không thêm quyết định |
| 22 | `QD-DEMO-22/v2` | `DEMO-A / RULE-DEMO-V03` | `GIAY-DEMO-22 → CD-DEMO-22`, `LK-DEMO-07` | `DA_GHI_NHAN`; có `DC-DEMO-22` và phê duyệt; `22/v1` với `DEMO-R` được giữ làm lịch sử |
| 23 | `QD-DEMO-23/v2` | `DEMO-A / RULE-DEMO-V03` | `GIAY-DEMO-23 → CD-DEMO-23`, `LK-DEMO-07` | `DA_GHI_NHAN`; mục `HC-02` đóng bằng tài liệu v2 và phê duyệt; v1 cùng tham chiếu cũ vẫn được giữ |

**Tổng kiểm soát:** ba quyết định hiện hành đã ghi nhận, đều có `DEMO-A`; số hiện hành có `DEMO-R` bằng 0; năm phiên bản **nguồn đã nhận được bảo toàn**, gồm cả `23/v1` từng chờ làm rõ. Năm phiên bản nguồn không có nghĩa năm lần ghi nhận chính thức hoặc năm dịch vụ. Số lần truyền, số sự kiện audit và số yêu cầu đính chính được báo riêng nếu cần, không suy ra từ số ba hay số năm.

**Đối chiếu ngoài sổ:** `CT-DEMO-22` vẫn giữ nghĩa vụ 200.000 đồng, gồm người sử dụng dịch vụ 80.000 và bên chi trả giả lập 120.000; thực nhận 80.000 và 0; chưa có bút toán điều chỉnh hay chi hoàn. Việc rà soát liên kết chứng từ cần tham chiếu `QD-DEMO-22/v2` và có chủ viện phí; biên bản sổ quyết định không tự tuyên bố việc viện phí đã xong. Các liên kết hồ sơ, lịch, lượt, chỉ định và kết quả không bị thao tác đổi mã làm thay đổi trạng thái.

Nếu có thông báo phối hợp, ghi riêng mã thông báo, phiên bản đích, nơi nhận được phép và bằng chứng phản hồi. Chưa có phản hồi thì việc theo dõi thông báo còn mở, dù sổ quyết định đã lưu đúng. Bài không giả định có một xác nhận chưa được đầu vào cung cấp.

### 7.7. Vì sao chọn cách thiết kế này?

1. **Giữ mã nguồn và tình trạng quản trị ở hai trục:** `23/v1` có `DEMO-A` nhưng chưa khớp tham chiếu. Tách hai trường cho phép giữ trung thực dữ liệu nguồn và giao việc làm rõ; đổi sang `DEMO-R` sẽ tạo một quyết định không tồn tại ở nguồn.
2. **Phân biệt ba loại phiên bản:** phiên bản quyết định nguồn, phiên bản bản ghi nội bộ và nhãn bộ quy tắc có mục đích riêng. Chúng không nhất thiết tăng cùng nhau. `RULE-DEMO-V03` chỉ là tham chiếu được cung cấp, không phải lệnh áp một bộ quy tắc mới.
3. **Lưu thay thế có phê duyệt thay vì sửa lịch sử:** đường nối `22/v2 → 22/v1` và `23/v2 → 23/v1` giải thích vì sao màn hình thay đổi. Một bản hiện hành duy nhất giúp báo cáo không cộng cả bản cũ lẫn mới, nhưng vẫn giữ bằng chứng từng thấy.
4. **Đóng đúng phạm vi, không đóng toàn chuỗi:** xác nhận sổ, phản hồi thông báo và đối soát chứng từ có các điều kiện đóng khác nhau. Vì vậy ba dòng đã ghi đúng không thể làm mất khoản phải thu 120.000 đồng hoặc biến một việc rà soát thành chứng từ hoàn.

### 7.8. Tiêu chí Given–When–Then và nhánh biên

| Mã | Given — Dữ kiện | When — Sự kiện kiểm chứng | Then — Kết quả quan sát được |
|---|---|---|---|
| SP-01 | `21/v1` đã lưu với `EV-DEMO-21-1` | Nhận lại cùng nguồn, cùng ID sự kiện và nội dung | Trả tham chiếu cũ; số quyết định hiện hành không tăng; lưu dấu vết nhận lại, không tạo phí |
| SP-02 | `23/v1` có `DEMO-A`, liên kết `LK-DEMO-06` trong khi bảng tham chiếu yêu cầu `LK-DEMO-07` | Đối chiếu hành chính | Giữ mã nguồn; `CHO_LAM_RO/HC-02`, chủ `HC-DEMO-01`; chưa tính vào hiện hành đã ghi nhận |
| SP-03 | Tài liệu `22/v2` thay v1 hợp lệ, người duyệt còn quyền và bản đích chưa đổi | Duyệt `DC-DEMO-22` | Chỉ v2 hiện hành; v1 và đường thay thế còn tra được; số hiện hành vẫn ba, không phải bốn |
| SP-04 | Người duyệt mở yêu cầu lúc có quyền nhưng quyền đã hết trước khi gửi xác nhận | Gửi thao tác duyệt | Bị chặn tại điểm xử lý, không đổi bản hiện hành; giữ chủ việc và lưu kết quả từ chối do quyền, không đổi mã quyết định nguồn |
| SP-05 | Chỉ có sự kiện đổi `22/v1` sang v2; chưa có chứng từ tài chính mới | Đối chiếu `CT-DEMO-22` | Nghĩa vụ 200.000, đã nhận 80.000, phải thu bên chi trả 120.000 và đã hoàn 0 giữ nguyên; cập nhật tham chiếu của việc rà soát, không tự đóng việc |

**Nhánh biên độc lập:** nếu cùng `EV-DEMO-21-1` tới lại nhưng nội dung khác, giữ bản đã ghi, tạo `HC-03` có chủ để làm rõ thay vì xử lý như một bản gửi lại hợp lệ. Nếu yêu cầu `DC-DEMO-22` nhắm v1 trong khi một đính chính hợp lệ khác đã thay bản hiện hành, không áp yêu cầu cũ để ghi đè; chuyển đối chiếu lại phiên bản và giữ lịch sử cả hai lần thao tác. Các nhánh này không được cộng dồn vào số liệu cuối ca thành công ở mục 7.6.

## 8. Liên quan viện phí: tạo việc đối soát, không tự suy diễn nghĩa vụ

Riêng `CD-DEMO-22` được cho sẵn một chứng từ mô phỏng `CT-DEMO-22`:

| Khoản mục giả lập | Số tiền |
|---|---:|
| Tổng nghĩa vụ đã ghi trên chứng từ | 200.000 đồng |
| Phần người sử dụng dịch vụ theo chứng từ | 80.000 đồng |
| Phần bên chi trả giả lập theo chứng từ | 120.000 đồng |
| Đã thu từ người sử dụng dịch vụ | 80.000 đồng |
| Đã thu từ bên chi trả giả lập | 0 đồng |

Trước mọi thao tác trong sổ quyết định, số tiền còn phải đối soát theo chứng từ đang có là `200.000 - 80.000 - 0 = 120.000 đồng`. Đây là phép tính trên dữ kiện giả lập, không phải xác nhận quyền lợi bảo hiểm hay mức thu thực tế.

Khi dòng 22 lần đầu mang mã `DEMO-R`, sổ chỉ có thể tạo **yêu cầu rà soát liên kết chứng từ** theo chính sách mô phỏng và quyền được cấp. Chưa có chứng từ điều chỉnh được phê duyệt thì cả năm số tiền trên giữ nguyên. Khi mã nguồn được đính chính thành `DEMO-A`, yêu cầu rà soát cũng phải trỏ tới phiên bản quyết định mới; điều đó vẫn không tự sinh khoản thu hay tự đóng việc đối soát.

Quy trình hủy dịch vụ hoặc hoàn tiền, nếu phát sinh ở một tình huống khác, phải có hồ sơ, thẩm quyền và chứng từ riêng. Không suy ra rằng có mã từ chối thì chắc chắn chưa phát sinh nghĩa vụ, hoặc đã có mã nhận thì chắc chắn được tính phí. Bài này không đưa ra quy tắc thanh toán dịch vụ thực tế.

## 9. Ngoại lệ hành chính và cách giữ trách nhiệm rõ ràng

| Ngoại lệ | Hành động trong sổ mô phỏng | Dữ liệu cần giữ |
|---|---|---|
| Thiếu tài liệu nguồn được phép ghi nhận | Đưa `CHO_LAM_RO`; giao việc bổ sung, không tự chọn mã quyết định | Mã lần nhập, dữ liệu đã nhận, người tiếp nhận, trường còn thiếu |
| Hai người cùng đính chính một phiên bản | Chỉ một yêu cầu có thể thay bản đích thành công; yêu cầu còn lại phải đối chiếu lại bản hiện hành | Phiên bản đích, yêu cầu xung đột, kết quả từng lần thao tác |
| Mã chỉ định đúng định dạng nhưng không khớp lượt được cấp | Dừng ghi nhận chính thức; không tìm bằng tên người rồi gán tùy ý | Mã tham chiếu mâu thuẫn và chủ hàng đợi |
| Tới hạn hành chính mà chưa có câu trả lời | Báo quá hạn cho vai trò có quyền; không tự gán `DEMO-A` hoặc `DEMO-R` | Hạn, lần phân công, diễn biến xử lý |
| Phát hiện lịch trùng hoặc nghi trùng hồ sơ | Tạo liên kết tới việc hành chính riêng; không tự hủy lịch hoặc hợp nhất hồ sơ | Hai tham chiếu nghi vấn, yêu cầu xem xét và phê duyệt riêng |
| Đã ghi nhận nhưng thông báo phối hợp chưa tới nơi | Giữ kết quả ghi nhận; theo dõi gửi lại thông báo theo mã sự kiện, tránh tạo việc trùng | Mã sự kiện, nơi nhận được phép, trạng thái gửi và xác nhận |
| Bản ghi đã liên kết tới kết quả hiện có | Không sửa hoặc xóa kết quả; chuyển yêu cầu đối chiếu có dẫn phiên bản tới vai trò được phép | Liên kết kết quả và phiên bản, yêu cầu đối chiếu, quyền truy cập |
| Người xem không có quyền lịch sử | Chỉ hiển thị tập thông tin được phép, không để lộ bản cũ qua tìm kiếm hoặc xuất danh sách | Quyết định cấp quyền và sự kiện truy cập theo phạm vi mô phỏng |

Hàng đợi không nên chỉ có nhãn “đang xử lý”. Mỗi mục cần thể hiện: vướng mắc gì, đang cần dữ kiện nào, ai đang giữ việc, hạn hành chính, lần cập nhật cuối và điều kiện đóng. Đóng mục làm rõ phải dẫn tới tài liệu giải quyết; không chỉ đổi trạng thái để giảm số tồn.

## 10. Audit và đối soát cuối kỳ thao tác

### 10.1. Một sự kiện lưu vết cần trả lời được gì?

- **Ai:** tài khoản, vai trò và phạm vi quyền tại lúc thao tác.
- **Làm gì:** nhập, ghi nhận, đưa vào hàng đợi, đề nghị đính chính, duyệt, từ chối yêu cầu hành chính hoặc xem lịch sử.
- **Với bản nào:** mã quyết định nguồn, phiên bản nguồn, mã bản ghi nội bộ và phiên bản liên kết.
- **Khi nào:** thời điểm phát hành do nguồn cung cấp và thời điểm hệ thống ghi nhận, không nhập nhằng hai mốc.
- **Dựa vào đâu:** tham chiếu tài liệu đầu vào hoặc phê duyệt, không tự thêm nội dung chuyên môn.
- **Kết quả:** thành công, bị chặn do quyền, xung đột phiên bản hoặc chuyển chờ làm rõ.

Audit cần đủ để truy vết nhưng không sao chép toàn bộ nội dung nhạy cảm vào mọi thông báo hay bảng xuất. Việc lưu trữ và truy cập audit phải có quyền riêng trong bài thiết kế.

### 10.2. Các phép đối soát của tình huống

| Đối soát | Kết quả mong đợi sau mục 7.5 |
|---|---|
| Mỗi quyết định nguồn có tối đa một phiên bản hiện hành đã ghi nhận | Ba quyết định, mỗi quyết định một bản hiện hành |
| Bản gửi lại không tạo quyết định mới | `EV-DEMO-21-1` gửi lại không làm tăng số ba |
| Phiên bản đính chính có nối lịch sử | `22/v2` nối `22/v1`; `23/v2` nối `23/v1` |
| Hàng đợi làm rõ có bằng chứng đóng | Mục của dòng 23 dẫn tới phiên bản 2 và phê duyệt liên quan |
| Không lẫn số phiên bản với số hiện hành | Năm phiên bản nguồn, ba bản hiện hành |
| Không có cập nhật tự động sang kết quả hoặc chỉ định | Không sinh kết quả, không đánh dấu chỉ định hoàn thành/hủy |
| Không có bút toán tài chính chỉ do đổi mã quyết định | Chứng từ giả lập giữ nguyên tổng 200.000 đồng và số đã thu 80.000 đồng |

Các phép đối soát chỉ chứng minh tính nhất quán của sổ trong phạm vi bài tập. Chúng không chứng nhận tính đúng đắn chuyên môn của quyết định nguồn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thiếu phiên bản liên kết thì hiển thị “từ chối” | Gộp vướng mắc nhập liệu với quyết định nguồn; người xem có thể hiểu nguồn đã đổi ý | Giữ mã `DEMO-A`, đặt `CHO_LAM_RO/HC-02`, chỉ rõ trường mâu thuẫn và chủ hàng đợi |
| Người nhập đổi `DEMO-R` sang `DEMO-A` để đi tiếp | Phân quyền nhập bị biến thành quyền ra quyết định; không còn nguồn chứng minh | Khóa giá trị của phiên bản đầu vào; chỉ ghi bản thay thế được nguồn cung cấp qua luồng đính chính có phê duyệt |
| Chỉ giữ trạng thái mới nhất | Không dựng lại được vì sao trước đây hiển thị mã khác | Giữ phiên bản, liên kết thay thế và thời điểm ghi nhận; cho người đủ quyền xem ảnh chụp tại mốc cũ |
| Dùng thứ tự số hoặc chữ của mã phiên bản để tự bỏ dữ liệu muộn | Thời điểm nhận không xác định quan hệ thay thế; có thể làm lùi bản hiện hành hoặc mất chứng cứ | Lưu lần nhận, đối chiếu nguồn và tài liệu thay thế; chuyển hàng đợi nếu chưa đủ căn cứ. Không suy thứ tự hiệu lực từ ID |
| Có `DEMO-R` thì hoàn toàn bộ 200.000; có `DEMO-A` thì tính thêm phí | Lẫn quyết định với chứng từ; phần 120.000 chưa thu cũng bị coi là tiền phải trả lại | Tạo việc rà soát có tham chiếu; chỉ đổi sổ tiền bằng chứng từ riêng được duyệt. Trong ca, thực nhận vẫn 80.000, đã hoàn 0 |
| Đếm năm phiên bản nguồn thành năm quyết định hiện hành | Trộn hạt dữ liệu lịch sử với hạt dữ liệu báo cáo hiện hành | Nhóm theo mã quyết định và chọn bản hiện hành đã ghi nhận bằng quan hệ được duyệt; báo riêng năm phiên bản nguồn và ba quyết định hiện hành |
| Đã mở màn hình duyệt thì cho duyệt dù quyền vừa hết | Kiểm quyền quá sớm, cho thao tác vượt phạm vi tại lúc có hiệu lực | Kiểm lại quyền và phiên bản ở điểm xử lý; chặn thao tác, giữ việc có chủ, lưu sự kiện kiểm soát |
| Đã lưu sổ là đóng cả việc thông báo và đối soát | Mất nghĩa vụ phối hợp hoặc công nợ còn mở chỉ vì một bước dữ liệu đã xong | Tách điều kiện đóng từng việc; thông báo cần bằng chứng đúng phạm vi, viện phí cần kết luận/chứng từ của vai trò được phép |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với ca ở mục 7. Mỗi bài chỉ dùng dữ kiện hành chính giả lập đã cho; không bổ sung tiêu chí nhận hoặc từ chối đối tượng thực.

### Bài tập 1: Trạng thái chưa rõ

**Đầu vào:** nguồn có quyền cung cấp `QD-EX1/v1`, mã `DEMO-A`, thẻ phi sinh học `THE-EX1`, chỉ định `CD-EX1`. Dữ liệu nguồn dẫn `LK-EX1/v4`, bảng tham chiếu hành chính đã được duyệt yêu cầu `LK-EX1/v5`; chưa có tài liệu làm rõ. Chủ hàng đợi là `HC-EX1`, mốc rà soát hành chính do đề cho là 10:00 ngày D. Người nhập đề nghị đổi mã thành `DEMO-R` để thể hiện đang bị chặn.

**Đầu ra:** lập một dòng xử lý gồm mã nguồn giữ lại, tình trạng quản trị, lý do, chủ việc, mốc rà soát và tối thiểu bốn dữ kiện lưu vết. Giải thích vì sao không đổi mã và điều gì cần có trước khi đóng việc.

### Bài tập 2: Đếm đúng đối tượng

**Đầu vào:** sổ độc lập `SO-EX2` bảo toàn năm phiên bản nguồn: `Q1/v1=DEMO-A`; `Q2/v1=DEMO-R`, được `Q2/v2=DEMO-A` thay hợp lệ; `Q3/v1=DEMO-A` từng chờ làm rõ, sau đó `Q3/v2=DEMO-A` đã ghi nhận hợp lệ. Các quan hệ thay thế đã được duyệt, không còn mục chờ. Một bản gửi lặp giống hệt `Q1/v1` cũng đã nhận, nhưng không sinh phiên bản nguồn mới.

**Đầu ra:** sửa báo cáo đang nói “năm quyết định hiện hành, một mã từ chối”. Nêu số quyết định hiện hành theo từng mã, số phiên bản nguồn được giữ và số mục chờ. Chỉ rõ bản nào vẫn phải tra được và vì sao bản gửi lại không tăng các số đó.

### Bài tập 3: Ranh giới tài chính

**Đầu vào:** riêng `CD-EX3` có chứng từ `CT-EX3`: nghĩa vụ 200.000 đồng, người sử dụng dịch vụ chịu 80.000 và đã nộp 80.000; bên chi trả giả lập chịu 120.000 và đã trả 0. `QD-EX3/v1` mang `DEMO-R`, sau đó nguồn đã cung cấp `QD-EX3/v2=DEMO-A` thay v1 hợp lệ. Người đối soát có quyền lập việc rà soát liên kết; chưa có bất kỳ phê duyệt điều chỉnh phí, hủy, hoàn hoặc chứng từ chi nào. Một người muốn hoàn ngay 200.000 khi nhìn bản v1.

**Đầu ra:** lập bảng nghĩa vụ, thực nhận, phải thu theo bên và số đã hoàn trước/sau ghi nhận v2. Nêu yêu cầu rà soát phải tham chiếu bản nào; chỉ ra hai quyền không thể suy ra từ quyền đối soát. Không tự tạo nghiệp vụ hoàn còn thiếu căn cứ.

### Bài tập 4: Thiết kế một đợt đính chính và bàn giao chưa xong

**Đầu vào:** sổ `SO-EX4` có bản hiện hành `QD-EX4/v2=DEMO-R`. Nguồn có quyền cung cấp sẵn v3 mang `DEMO-A`, tham chiếu `LK-EX4/v8`, tài liệu nêu rõ thay v2. Hai yêu cầu hành chính X và Y khác mã đều nhắm bản đích v2; không phải hai lần gửi cùng một yêu cầu. Y đã được duyệt và lưu v3 hợp lệ, X còn mở ở màn hình cũ. Khi X gửi phê duyệt, hiện hành đã là v3. Việc `TB-EX4` thông báo v3 tới vai trò được phép mới có biên nhận kỹ thuật, chưa có xác nhận đối chiếu theo phạm vi; chủ theo dõi là `DP-EX4`, mốc rà soát giả lập 11:00 ngày D. Không có chứng từ tài chính mới và không có quyết định nguồn nào khác.

**Đầu ra:** lập bảng kết luận cho X, Y, bản hiện hành, lịch sử và `TB-EX4`; nêu số quyết định hiện hành và số phiên bản nguồn cần bảo toàn. Viết bốn tiêu chí Given–When–Then về bản đích cũ, quyền tại điểm duyệt, phản hồi thông báo và ranh giới tài chính; giải thích điều kiện để đóng từng việc mà không thay quyết định nguồn.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Giữ `QD-EX1/v1: DEMO-A`; `recordState=CHO_LAM_RO`, lý do hành chính `HC-02`, chủ `HC-EX1`, rà soát 10:00 ngày D. Lưu tối thiểu nguồn có quyền và mã sự kiện, cặp tham chiếu v4/v5, người/giờ tiếp nhận, dữ liệu nguồn nguyên gốc, mã mục hàng đợi và kết quả thao tác. Đổi sang `DEMO-R` sẽ bịa một mã nguồn không được cung cấp. Đóng việc cần tài liệu làm rõ hoặc đính chính có thẩm quyền, tham chiếu khớp và đọc lại kết quả; tới 10:00 chỉ phát sinh rà soát/quá hạn, không tự cho qua.

**Bài 2.** Có **ba** quyết định hiện hành đã ghi nhận: Q1/v1, Q2/v2, Q3/v2; cả ba `DEMO-A`, số hiện hành `DEMO-R` bằng **0**. Giữ **năm** phiên bản nguồn; mục chờ **0**. Q2/v1 mang mã cũ và Q3/v1 từng chờ làm rõ vẫn tra được cùng quan hệ thay thế và bằng chứng xử lý. Lần gửi lại Q1/v1 chỉ thêm dấu vết truyền/nhận, không phải quyết định hay phiên bản mới. Không lấy số dòng audit làm số quyết định.

**Bài 3.** Cả trước và sau khi ghi nhận v2, bảng tiền vẫn là:

| Bên | Nghĩa vụ | Đã nhận | Phải thu | Đã hoàn |
|---|---:|---:|---:|---:|
| Người sử dụng dịch vụ | 80.000 | 80.000 | 0 | 0 |
| Bên chi trả giả lập | 120.000 | 0 | 120.000 | 0 |
| Tổng | 200.000 | 80.000 | 120.000 | 0 |

Đối chiếu `200.000 = 80.000 + 120.000`. Trong đề chưa có căn cứ xác lập một khoản phải hoàn; không tự hiển thị 200.000 phải hoàn chỉ từ mã v1. Việc rà soát trỏ tới QD-EX3/v2 hiện hành, vẫn giữ dấu vết từng tham chiếu v1 và có người theo dõi. Quyền lập bảng không cho phép duyệt điều chỉnh phí hay chi hoàn; hai loại quyền/chứng từ này phải có riêng. Đổi mã không phải bằng chứng đã nhận hoặc đã chi thêm tiền.

**Bài 4.** Kết luận phù hợp:

| Phạm vi | Kết luận | Bằng chứng và việc tiếp |
|---|---|---|
| Y | Đã ghi nhận đính chính hợp lệ | Dẫn tài liệu v3, phê duyệt, phiên bản đích v2 và kết quả lưu/đọc lại |
| X | Xung đột bản đích, chưa áp thay đổi | Giữ yêu cầu và lần thao tác; đối chiếu v3 hiện hành, không tạo v4 hoặc đổi mã để hết xung đột |
| Quyết định hiện hành | Một quyết định, QD-EX4/v3 có DEMO-A | Một bản hiện hành; giữ hai phiên bản nguồn v2/v3 cùng quan hệ thay thế |
| TB-EX4 | Chưa đủ căn cứ đóng việc xác nhận đối chiếu | Biên nhận kỹ thuật không phải xác nhận phạm vi; DP-EX4 theo dõi, rà soát 11:00, thông báo lại theo cùng việc/phạm vi nếu được phép |
| Tài chính | Không đổi do đính chính này | Chưa có chứng từ mới; không tạo thu, điều chỉnh hoặc hoàn |

Bốn tiêu chí kiểm chứng:

1. **Given** Y đã lưu v3, X còn nhắm v2, **When** X gửi duyệt, **Then** báo xung đột, giữ v3 và lịch sử, không sinh bản hiện hành thứ hai hoặc phiên bản nguồn mới.
2. **Given** một người mở yêu cầu khi có quyền nhưng quyền đã bị thu hồi trước điểm duyệt, **When** gửi xác nhận, **Then** chặn theo quyền hiện tại, lưu lần bị chặn và giữ chủ việc; không đổi mã nguồn để bỏ qua kiểm soát. Đây là nhánh kiểm riêng, không sửa dữ kiện Y đã thành công.
3. **Given** TB-EX4 mới có biên nhận kỹ thuật, **When** chốt biên bản theo dõi, **Then** còn việc xác nhận đúng v3/phạm vi, chủ DP-EX4 và mốc 11:00; chỉ đóng sau bằng chứng đáp ứng tiêu chí được giao, không vì hết hạn.
4. **Given** không có chứng từ tài chính mới, **When** v3 được ghi nhận, **Then** các số nghĩa vụ/thu/hoàn không tự thay đổi; việc rà soát tài chính nếu có phải có chủ và kết luận riêng.

X chỉ được đóng theo kết luận xung đột đã được người có quyền xử lý và lưu căn cứ; không gọi X là đã áp dụng thành công. Y và việc ghi nhận có thể hoàn tất trong khi TB-EX4 còn mở.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bản có mã DEMO-A vẫn có thể ở CHO_LAM_RO mà không mâu thuẫn?
2. Nhãn RULE-DEMO-V03 có cho hệ thống quyền tự áp “phiên bản mới nhất” lên quyết định cũ không?
3. Vì sao mã quyết định nguồn, phiên bản nguồn và phiên bản bản ghi nội bộ cần được giữ riêng?
4. Một phê duyệt hành chính có xác nhận nội dung chuyên môn của quyết định nguồn không? Vì sao?
5. Khi bản ghi đã lưu đúng nhưng nơi phối hợp chưa xác nhận, phần nào có thể xong và phần nào còn phải theo dõi?
6. Audit và nguồn gốc dữ liệu khác nhau ở câu hỏi nào; có nên công khai toàn bộ lịch sử cho người chỉ có quyền xem hiện hành không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. DEMO-A là mã do nguồn cho sẵn; CHO_LAM_RO nói sổ còn thiếu căn cứ hành chính như tham chiếu hoặc quyền. Hai trường trả lời hai câu hỏi khác nhau, không được đổi mã nguồn để biểu diễn tình trạng nhập liệu.
2. Không. Đó là nhãn nguồn đã cung cấp, không chứa tiêu chí và không phải chỉ thị tự cập nhật. Sửa nhãn cần đầu vào đính chính có thẩm quyền và dấu vết, không diễn giải số 03 thành quyền áp quy tắc khác.
3. Mã nguồn giữ danh tính quyết định, phiên bản nguồn giữ nội dung nguồn từng cung cấp, còn phiên bản nội bộ phản ánh thay đổi trong sổ. Đánh đồng chúng khiến lần cập nhật hành chính bị hiểu thành quyết định mới hoặc bản nguồn mới.
4. Không. Người duyệt xác nhận việc ghi nhận tài liệu đúng nguồn/phạm vi/phiên bản trong quyền được giao. Bài không cung cấp hoặc đánh giá căn cứ chuyên môn; trách nhiệm nguồn vẫn tách biệt.
5. Việc ghi nhận sổ có thể xong sau lưu và đọc lại hợp lệ; việc thông báo/đối chiếu vẫn cần chủ, mốc theo dõi và bằng chứng phản hồi đúng phạm vi. Một kết quả lưu thành công không chứng minh bên khác đã thấy bản mới.
6. Nguồn gốc giải thích bản dữ liệu được tạo hoặc thay đổi từ đầu vào và hoạt động nào; audit giúp kiểm tra ai đã truy cập/thao tác, lúc nào và kết quả kiểm soát ra sao. Hai loại có thể liên quan nhưng không thay nhau. Người chỉ được xem hiện hành không tự có quyền đọc mọi lịch sử hoặc nhật ký; xuất dữ liệu phải theo đúng phạm vi.

</details>

## Checklist trước khi xuất bản

- [ ] Mã quyết định là dữ kiện được cung cấp, không có tiêu chí để người dùng tự chọn nhận/từ chối đối tượng thực.
- [ ] Mọi ví dụ dùng thẻ giấy phi sinh học và mã giả lập, không có dữ liệu người thật hoặc nội dung kỹ thuật chuyên môn.
- [ ] Đã tách mã quyết định, tình trạng bản ghi và trạng thái hàng đợi.
- [ ] Hồ sơ, lịch, lượt, chỉ định, kết quả và chứng từ có tham chiếu riêng, không tự chuyển trạng thái lẫn nhau.
- [ ] Bản gửi lại cùng nguồn/ID/nội dung không tạo quyết định mới; nội dung khác cùng mã sự kiện có ngoại lệ riêng.
- [ ] Đính chính có đầu vào thay thế, phê duyệt, phiên bản đích và đường nối về bản cũ; không dựa vào thứ tự chữ/số của ID.
- [ ] Mục chờ có chủ sở hữu, hạn hành chính và bằng chứng giải quyết; hết hạn không tự đổi mã nguồn.
- [ ] Quyền được xét tại lúc thao tác; xem lịch sử và duyệt đính chính là các quyền tách biệt.
- [ ] Báo cáo phân biệt số quyết định hiện hành, số phiên bản nguồn và số mục chờ; ca chính khớp 3/5/0 ở mốc cuối.
- [ ] Quyết định đầu vào không tự tạo kết quả, hủy chỉ định, thu tiền hoặc hoàn tiền; CT-DEMO-22 vẫn khớp 200.000 = 80.000 + 120.000.
- [ ] Thông báo phối hợp có phiên bản đích, nơi nhận được phép và bằng chứng đúng phạm vi; thiếu phản hồi vẫn có người theo dõi.
- [ ] Audit, nguồn gốc và báo cáo lịch sử giữ được dấu vết trước/sau nhưng không lộ nội dung ngoài quyền.

## Ghi nhớ

Điểm cốt lõi là quản trị trung thực một quyết định đã được cung cấp: đúng nguồn, đúng tham chiếu, đúng phiên bản, đúng quyền và có thể đối soát. Nội dung căn cứ chuyên môn của quyết định luôn nằm ngoài sổ mô phỏng và ngoài phạm vi bài học này.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu, chỉ dùng để tham khảo **mô hình dữ liệu**. Các mã, quyền, chính sách tách người đề nghị/người duyệt và giả định tiền của bài là thiết kế học tập, không được coi là quy định FHIR hoặc quy trình chuyên môn thực tế.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tra phần Scope and Usage, trạng thái, người phụ trách, đầu vào/đầu ra của công việc; tham khảo cách mô hình hàng đợi làm rõ và việc theo dõi riêng.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra nguồn tạo hoặc sửa một phiên bản dữ liệu, tác nhân và quan hệ tới bản đích; hỗ trợ thiết kế đường chứng cứ của đính chính.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra nhật ký truy cập/thao tác, chủ thể, thời điểm và kết quả để phân biệt lưu vết an ninh với nguồn gốc dữ liệu.
4. [HL7 FHIR R4 — Resource, Metadata và phiên bản](https://hl7.org/fhir/R4/resource.html): tra sự khác nhau giữa định danh, phiên bản bản ghi và phiên bản nghiệp vụ; không suy thứ tự hiệu lực từ chữ hoặc số của versionId.
