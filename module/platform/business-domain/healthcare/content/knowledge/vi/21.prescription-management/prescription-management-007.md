# Sửa đơn trước khi cấp phát và thông báo cho nhà thuốc đang xử lý

> **Trọng tâm:** một thông báo vận hành mô phỏng phải gắn với đúng sự kiện, đúng hồ sơ công việc, đúng cặp mã tài liệu và đúng bên đang phụ trách. **Nguyên tắc cốt lõi:** xác nhận của bên nhận chỉ chứng minh việc đối soát siêu dữ liệu, không chứng minh tính phù hợp chuyên môn và không cho phép cấp phát.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trạng thái vận chuyển thông điệp với kết quả đối soát nghiệp vụ của bên nhận mô phỏng.
- Xác định đúng các mã liên kết cần có để tránh gắn thông báo vào nhầm người bệnh, lượt khám hoặc công việc.
- Lập bảng trạng thái cho hồ sơ đối soát, bao gồm thông báo trùng, phản hồi muộn, đổi bên phụ trách và thiếu bằng chứng.
- Chỉ ra dữ liệu từng vai trò được xem, bằng chứng phải lưu và phần viện phí không được tự động thay đổi.
- Viết tiêu chí nghiệm thu dựa trên nhật ký và phản hồi mô phỏng, không dựa vào một biểu tượng “đã gửi”.

Bài không nhắc lại kỹ thuật BA nền tảng đã có trong BUSINESS_ANALYSIS. Nội dung đi thẳng vào ranh giới các đối tượng nghiệp vụ y tế và trách nhiệm bàn giao.

## 1. Phạm vi: đối soát sự kiện thay thế đã được cho phép

Trong chương **Đơn thuốc** của BUSINESS_DOMAIN_HEALTHCARE, bài này tập trung vào một vấn đề vận hành: khi đầu mối mô phỏng đang xử lý một hồ sơ công việc, làm sao chứng minh họ đã nhận biết đúng sự kiện thay thế tài liệu liên quan, thay vì chỉ thấy thông báo đã gửi?

Cụm từ “sửa đơn” trong tiêu đề được giới hạn như sau: **quyết định thay thế và tài liệu thay thế đã được người có thẩm quyền cho phép ở ngoài bài học**. Người học chỉ nhận hai mã gói tài liệu đóng kín cùng mã bằng chứng cho phép. Không mở nội dung gói, không tạo hoặc thay đổi đơn, không hướng dẫn phê duyệt, ký, phát hành lại, mua hay cấp phát thuốc. Không có tên thuốc, liều, đường dùng, dữ liệu người bệnh thật hoặc liên hệ với nhà thuốc thật.

Các trạng thái, mã và mốc thời gian dưới đây là quy ước của hệ thống học tập, không phải quy trình dùng tại một cơ sở thật. Nếu gặp tài liệu chưa có bằng chứng cho phép, người học ghi nhận ngoại lệ; không tự đưa ra quyết định thay thế.

## 2. Phân biệt các đối tượng trước khi liên kết thông báo

| Đối tượng | Vai trò trong tình huống | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `NB-MP-007` | Định danh giả lập của người có liên quan | Có cùng hồ sơ không có nghĩa mọi công việc thuộc cùng một lượt khám |
| Lịch hẹn `LH-MP-007` | Kế hoạch đến cơ sở | Một lịch hẹn không chứng minh một lượt khám đã hình thành hoặc đã hoàn tất |
| Lượt khám `LK-MP-007` | Bối cảnh vận hành của sự kiện | Không dùng lịch hẹn thay cho mã lượt khám khi đối soát |
| Chỉ định dịch vụ `CD-MP-007` | Đối tượng nghiệp vụ riêng, có vòng đời riêng | Không bị hủy chỉ vì có sự kiện thay thế tài liệu đơn thuốc |
| Gói tài liệu đơn `GOI-A` và `GOI-B` | Hai mã tham chiếu đóng kín do nguồn có thẩm quyền cung cấp | Không đọc, soạn, chỉnh nội dung hoặc suy ra hướng dẫn sử dụng từ mã gói |
| Kết quả `KQ-MP-007` | Thông tin kết quả của dịch vụ, có lịch sử riêng | Không bị ghi đè khi hồ sơ đối soát đơn thay đổi |
| Công việc mô phỏng `CV-MP-007` | Bản ghi đầu mối nào đang phụ trách đối soát | Nhận công việc không đồng nghĩa đã đối soát thành công |
| Hồ sơ tài chính `TC-MP-007` | Phân bổ và đối chiếu khoản dịch vụ độc lập | Xác nhận nhận biết sự kiện không phải chứng từ thu, hoàn hoặc chấp nhận thanh toán bảo hiểm |

`GOI-A` và `GOI-B` chỉ là nhãn không chứa nội dung. Quan hệ “B thay thế A” đã nằm trong sự kiện đầu vào được cho phép; bài học không tạo ra quan hệ đó. Không so sánh chữ cái hay phần số để tự quyết định gói nào mới hơn.

**Ví dụ nhầm liên kết:** `NB-MP-007` có hai lịch hẹn gần nhau và hai lượt khám khác nhau. Một phản hồi chỉ ghi mã người bệnh chưa đủ để đóng hồ sơ `CV-MP-007`; phải khớp cả lượt khám, công việc và sự kiện được giao. Việc phát hiện lịch trùng được chuyển thành hồ sơ điều phối lịch riêng, không tự gộp hai lượt khám.

## 3. Mô hình trách nhiệm và quyền truy cập

Điểm xuất phát là một **sự kiện thay thế đã có bằng chứng cho phép** từ nguồn giả lập được tin cậy theo thiết kế bài tập. Không coi nội dung tự do trong một tin nhắn là bằng chứng này.

| Vai trò mô phỏng | Được làm trong bài | Không được làm trong bài |
|---|---|---|
| Nguồn sự kiện đã được cấu hình | Cung cấp mã sự kiện, cặp mã gói và tham chiếu bằng chứng có sẵn | Không nhận yêu cầu để người học tạo, sửa hay phát hành tài liệu đơn |
| Điều phối hồ sơ đối soát | Kiểm tra liên kết siêu dữ liệu, theo dõi bên phụ trách, ghi ngoại lệ | Không tự cấp bằng chứng cho phép; không sửa nội dung gói |
| Tài khoản đơn vị nhà thuốc giả lập được giao việc | Xem siêu dữ liệu tối thiểu của công việc được giao; trả phản hồi đối soát mô phỏng | Không xem hồ sơ của đơn vị khác; không biến phản hồi thành quyết định chuyên môn |
| Nhân sự tài chính mô phỏng | Xem mã hồ sơ tài chính và phân bổ đã được xác nhận từ nguồn tài chính riêng | Không lấy trạng thái thông báo để tự thu thêm, hoàn tiền hoặc đổi bên chịu phí |
| Kiểm soát truy cập và kiểm toán | Xem bằng chứng phù hợp quyền hạn để kiểm tra ai truy cập, ghi nhận gì | Không sửa lại lịch sử để làm báo cáo hết ngoại lệ |

Phân quyền cần xét **vai trò, cơ sở, công việc được giao và mục đích truy cập**, không chỉ chức danh. Tài khoản từng phụ trách công việc không mặc nhiên có quyền xác nhận cho lần giao mới. Dữ liệu gửi vào nhật ký chỉ gồm các mã giả lập cần thiết; không sao chép toàn bộ tài liệu vào nội dung thông báo hoặc log lỗi.

HL7 FHIR R4 có tài nguyên **Task** để biểu diễn công việc, người phụ trách và trạng thái thực hiện. Đây là tài liệu tham khảo cho cách tách công việc khỏi đối tượng mà công việc tham chiếu. Các trạng thái của bài này là quy ước riêng, không phải bộ mã Task chuẩn hoặc một cấu hình tích hợp FHIR hoàn chỉnh. [Tham khảo HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html).

## 4. Bộ siêu dữ liệu để chứng minh đã đối soát đúng

### 4.1. Hồ sơ sự kiện đầu vào

| Trường logic | Giá trị giả lập | Ý nghĩa kiểm soát |
|---|---|---|
| `event_ref` | `SK-MP-007` | Nhận biết một sự kiện duy nhất, ổn định khi ghi nhận lại cùng sự kiện |
| `subject_ref` | `NB-MP-007` | Liên kết đến hồ sơ người bệnh giả lập |
| `encounter_ref` | `LK-MP-007` | Tách khỏi lịch hẹn và các lượt khám khác |
| `old_package_ref` | `GOI-A` | Mã gói trước trong quan hệ đã được cho phép |
| `replacement_package_ref` | `GOI-B` | Mã gói thay thế có sẵn, không chứa nội dung đơn |
| `authorization_evidence_ref` | `BC-CP-007` | Dẫn đến bằng chứng cho phép được cung cấp từ ngoài bài |
| `assignment_ref` | `PG-007-A` | Nhận biết một lần giao công việc cụ thể |
| `work_item_ref` | `CV-MP-007` | Nhóm các bản ghi đối soát của công việc |
| `recipient_queue_ref` | `HANG-DOI-MP-01` | Hàng đợi nội bộ giả lập, không phải địa chỉ liên hệ thật |
| `attempt_ref` | `LAN-GHI-01` | Phân biệt các lần ghi nhận vận chuyển, không tạo thêm sự kiện nghiệp vụ |
| `occurred_at` / `recorded_at` | Mốc phát sinh / mốc ghi nhận | Giải thích thông tin đến muộn, không dùng riêng thứ tự đến để quyết định tính hợp lệ |

Mã bằng chứng là tham chiếu, không phải một “mật khẩu chấp nhận”. Tiêu chí hợp lệ của nguồn và bằng chứng phải được xác định trước trong mô hình kiểm thử. Khi thiếu thông tin để xác minh, kết quả đúng là **chưa đủ bằng chứng**, không phải tự đánh dấu hợp lệ.

### 4.2. Hai lớp phản hồi phải tách riêng

1. **Biên nhận kỹ thuật mô phỏng:** hệ thống học tập đã lưu thông điệp hoặc đưa vào hàng đợi. Nó chỉ trả lời “đã ghi nhận ở lớp vận chuyển chưa?”.
2. **Phản hồi đối soát nghiệp vụ mô phỏng:** tài khoản được giao việc đã đối chiếu đúng mã sự kiện, công việc, lần giao và cặp gói. Nó trả lời “bên nhận có đang nói về đúng sự kiện được giao không?”.

Một phản hồi nghiệp vụ cần có mã phản hồi riêng, bộ khóa liên kết nêu trên, vai trò phản hồi, mốc ghi nhận và kết quả đối soát. Mẫu nội dung dưới đây chỉ dùng trong bộ dữ liệu học tập, không gửi đi đâu:

```text
MA_PHAN_HOI: PH-MP-007
MA_SU_KIEN: SK-MP-007
MA_HO_SO_NGUOI_BEN: NB-MP-007
MA_LUOT_KHAM: LK-MP-007
MA_CONG_VIEC: CV-MP-007
LAN_GIAO: PG-007-A
HANG_DOI_GIA_LAP: HANG-DOI-MP-01
GOI_TRUOC: GOI-A
GOI_THAY_THE_DA_DUOC_CHO_PHEP: GOI-B
BANG_CHUNG_CHO_PHEP_CO_SAN: BC-CP-007
VAI_TRO_GIA_LAP: TAI_KHOAN_DOI_SOAT_DUOC_GIAO
MOC_GHI_NHAN: 2030-04-12T09:04:00+07:00
KET_QUA: KHOP_SIEU_DU_LIEU
PHAM_VI: Chi xac nhan doi soat ma tham chieu trong mo phong
KHONG_PHAI: Phe duyet noi dung don hoac cho phep cap phat
```

Phản hồi “đã xem” không kèm bộ khóa chỉ là thông tin phụ. Không dùng nó để đóng hồ sơ. Hai dòng cùng mã sự kiện nhưng khác cặp gói là mâu thuẫn cần điều tra, không phải hai bản sao tương đương.

## 5. Vòng đời hồ sơ đối soát mô phỏng

Trạng thái này thuộc **hồ sơ theo dõi việc thông báo**, không phải trạng thái đơn thuốc hay hoạt động cấp phát.

| Trạng thái quy ước | Điều đã biết | Điều chưa được phép kết luận |
|---|---|---|
| `DA_TIEP_NHAN_SU_KIEN` | Có sự kiện được ghi nhận để kiểm tra siêu dữ liệu | Bên nhận đã biết sự kiện |
| `CHO_DOI_SOAT` | Liên kết và bằng chứng đầu vào đạt điều kiện mô phỏng; có đúng lần giao | Bên nhận đã xác nhận |
| `DA_CO_BIEN_NHAN` | Đã có bằng chứng vận chuyển trong mô phỏng | Đối soát nghiệp vụ đã xong |
| `DA_DOI_SOAT` | Có phản hồi hợp lệ khớp toàn bộ bộ khóa của lần giao hiện hành | Nội dung đơn đúng chuyên môn hoặc có thể cấp phát |
| `NGOAI_LE` | Thiếu, sai, quá hạn theo quy ước, hoặc có bằng chứng mâu thuẫn | Được bỏ qua bước kiểm tra hoặc dùng lại phản hồi cũ |

```mermaid
flowchart TD
    A["Sự kiện đã được cho phép - chỉ mã tham chiếu"] --> B{"Đủ bằng chứng và khớp liên kết?"}
    B -- "Không" --> X["Ngoại lệ - ghi lý do và đầu mối đối chiếu giả lập"]
    B -- "Có" --> C["Hồ sơ đối soát và lần giao hiện hành"]
    C --> D["Biên nhận kỹ thuật mô phỏng - chưa đóng hồ sơ"]
    D --> E{"Có phản hồi mới cần đối soát?"}
    E -- "Chưa" --> W{"Đã vượt hạn kiểm thử?"}
    W -- "Chưa" --> H["Giữ chờ và lưu bằng chứng hiện có"]
    H --> E
    W -- "Rồi" --> X
    E -- "Có" --> K{"Khớp bộ khóa, quyền và không còn mâu thuẫn?"}
    K -- "Không" --> R["Lưu phản hồi không hợp lệ và lý do"]
    R --> J{"Còn xung đột của hồ sơ hiện hành?"}
    J -- "Có" --> X
    J -- "Không" --> H
    K -- "Có" --> F["Đã đối soát siêu dữ liệu"]
    F --> G["Kết thúc theo dõi thông báo - không quyền cấp phát"]
```

Sơ đồ không bao gồm bất kỳ bước chỉnh sửa tài liệu hoặc thao tác cấp phát nào. Nhánh ngoại lệ chỉ có nhiệm vụ ghi nhận và phân công kiểm tra trong mô phỏng. Không có nhánh tự chuyển tiếp để xử lý thuốc khi thiếu xác nhận.

Sơ đồ minh họa nhánh đã có biên nhận kỹ thuật. Phản hồi lạc công việc được lưu riêng có lý do; nếu không làm phát sinh xung đột của hồ sơ hiện hành, hồ sơ đó vẫn chờ phản hồi hợp lệ thay vì bị coi là đã hoàn tất. Ngược lại, hai bản cùng mã sự kiện nhưng khác cặp gói là xung đột của chính hồ sơ và phải vào `NGOAI_LE`.

### 5.1. Điều kiện đóng hồ sơ thông báo

Một hồ sơ chỉ được ghi `DA_DOI_SOAT` khi đồng thời có:

- Bằng chứng đầu vào đủ theo giả định của bài, không có xung đột định danh chưa giải quyết.
- Cặp mã gói trên phản hồi khớp cặp mã trên sự kiện đầu vào.
- Phản hồi thuộc đúng sự kiện, công việc, bên nhận và lần giao hiện hành.
- Tài khoản phản hồi có quyền đối với lần giao tại thời điểm phản hồi.
- Không còn mâu thuẫn chưa xử lý trong chính hồ sơ đối soát đó.

Đây là điều kiện hoàn tất **công việc theo dõi thông báo**, không phải điều kiện để thực hiện một dịch vụ y tế. Giao diện phải hiển thị rõ phạm vi này thay vì một nút xanh chung mang nhãn “được xử lý”.

### 5.2. Đã có biên nhận nhưng chưa có phản hồi

Nếu đã có biên nhận kỹ thuật, trạng thái vẫn chưa đạt `DA_DOI_SOAT`. Khi vượt hạn kiểm thử do cơ sở giả lập quy định, hồ sơ vào danh sách cần kiểm tra. Người học ghi mã người phụ trách và lý do chờ trong dữ liệu mô phỏng, không tìm số điện thoại, không gọi hoặc gửi thông điệp thật.

Ngưỡng thời gian là tham số của bài tập và phải được người thiết kế xác định. Không gán một mốc chung cho mọi cơ sở, không coi hết hạn là đồng ý ngầm.

## 6. Sản phẩm mẫu: biên nhận không thay thế xác nhận

### 6.1. Dữ kiện

Cơ sở giả lập `CS-MP-01` đang theo dõi công việc `CV-MP-007` thuộc lượt khám `LK-MP-007` của hồ sơ `NB-MP-007`. Hàng đợi giả lập `HANG-DOI-MP-01` là bên nhận của lần giao `PG-007-A`.

Nguồn đầu vào cung cấp sự kiện `SK-MP-007`: quan hệ `GOI-B` thay thế `GOI-A` đã được cho phép với bằng chứng `BC-CP-007`. Người học chỉ có siêu dữ liệu và không có nội dung gói. Dữ liệu đầu vào của tình huống xác nhận **chưa ghi nhận cấp phát**; bài không tìm hiểu hay thực hiện công việc cấp phát.

Tất cả mốc dưới đây cùng ngày giả lập `2030-04-12`, múi giờ `+07:00`:

| Mốc | Bản ghi trong bộ dữ liệu | Nhận định vận hành |
|---|---|---|
| 09:00 | `SK-MP-007` được ghi nhận, đủ bằng chứng và khớp lượt khám | Có thể lập hồ sơ theo dõi đối soát trong mô phỏng |
| 09:01 | Lần ghi nhận `LAN-GHI-01` có biên nhận kỹ thuật | Chưa có phản hồi nghiệp vụ |
| 09:03 | `PH-MP-X` ghi đúng người bệnh nhưng thuộc `CV-MP-006` | Không đạt bộ khóa của công việc đang xét |
| 09:04 | `PH-MP-007` khớp toàn bộ bộ khóa của `PG-007-A` và cặp `GOI-A`/`GOI-B` | Đủ bằng chứng đối soát siêu dữ liệu cho lần giao này |
| 09:05 | Bản sao nguyên vẹn của `SK-MP-007` được ghi nhận lại | Ghi một lần vận chuyển nữa, không tạo sự kiện hay công việc nghiệp vụ mới |

### 6.2. Lập luận cần có

Tại 09:01, màn hình hiển thị `DA_CO_BIEN_NHAN` và “chưa có phản hồi đối soát hợp lệ”. Tại 09:03, hệ thống giữ lại phản hồi không khớp trong lịch sử ngoại lệ, không gắn nó cho công việc khác chỉ vì cùng mã người bệnh. Tại 09:04, hồ sơ hiện hành có thể ghi `DA_DOI_SOAT` sau khi kiểm tra quyền phản hồi và không còn mâu thuẫn cần xử lý.

Bản ghi 09:05 không được làm tăng số hồ sơ cần đối soát hoặc xóa phản hồi 09:04. Cần phân biệt mã sự kiện ổn định với mã lần ghi nhận. Nếu cùng mã sự kiện nhưng nội dung khóa khác nhau, đó không phải trường hợp lặp hợp lệ.

### 6.3. Tiêu chí nghiệm thu của tình huống

- Sau 09:01, truy vấn danh sách chưa có phản hồi hợp lệ vẫn tìm thấy `CV-MP-007`.
- Phản hồi 09:03 không làm thay đổi kết quả đối soát của `CV-MP-007`.
- Sau 09:04, bằng chứng dẫn đến đúng `PH-MP-007`, `PG-007-A`, `BC-CP-007` và cặp gói đã cho phép.
- Sau 09:05, tổng số sự kiện nghiệp vụ `SK-MP-007` vẫn là một; lịch sử có thể có nhiều lần ghi nhận vận chuyển.
- Không bản ghi nào trong tình huống tạo nội dung đơn, bằng chứng phê duyệt mới, chứng từ thu tiền hay bản ghi cấp phát.

### 6.4. Bộ quy tắc và đầu ra nghiệm thu hoàn chỉnh

Trong bộ dữ liệu mẫu, nguồn đã được cấu hình xác nhận `BC-CP-007` hợp lệ, quyền của tài khoản thuộc `PG-007-A` còn hiệu lực tại 09:04 và không có đổi lần giao. Các điều kiện này là dữ kiện kiểm thử được cung cấp, không phải kết luận suy ra từ việc nhìn thấy một mã bằng chứng. Bản phản hồi sai công việc tại 09:03 được lưu riêng với lý do không thuộc phạm vi; nó không trở thành phản hồi hợp lệ của `CV-MP-007`.

**Bảng quyết định của hồ sơ theo dõi** được đánh giá theo thứ tự từ trên xuống khi tiếp nhận một bản ghi mới. Phản hồi đã bị loại có lưu lý do không tự trở thành một mâu thuẫn đang mở mãi mãi; lần đánh giá sau dựa trên bằng chứng hợp lệ và các xung đột chưa giải quyết. “Đóng” trong bảng chỉ có nghĩa hoàn tất đối soát siêu dữ liệu.

| Ưu tiên | Điều kiện quan sát trong dữ liệu mô phỏng | Đầu ra và bằng chứng cần giữ |
|---|---|---|
| 1 | Thiếu bằng chứng có sẵn, xung đột cùng mã sự kiện hoặc đầu vào ngoài giả định | `NGOAI_LE`; lưu mã lỗi, bản gốc và đầu mối đối chiếu; không tạo hồ sơ hoàn tất |
| 2 | Phản hồi đang đánh giá sai công việc, lần giao, hàng đợi, cặp gói hoặc không đạt quyền | Lưu phản hồi không hợp lệ và lý do; không dùng phản hồi này để đóng; đánh giá kết quả hiện hành theo bằng chứng hợp lệ còn hiệu lực, nếu có xung đột chưa xử lý thì giữ `NGOAI_LE` |
| 3 | Chưa có phản hồi hợp lệ, đã vượt hạn kiểm thử được cấu hình | `NGOAI_LE`; ghi bằng chứng đã có và thời điểm vượt hạn; không coi im lặng là đồng ý |
| 4 | Chưa có phản hồi hợp lệ, chưa vượt hạn, đã có biên nhận | `DA_CO_BIEN_NHAN`; vẫn có trong danh sách chờ phản hồi |
| 5 | Chưa có phản hồi hợp lệ, chưa vượt hạn, chưa có biên nhận | `CHO_DOI_SOAT`; không tự tạo bằng chứng vận chuyển |
| 6 | Đủ bằng chứng, phản hồi khớp toàn bộ khóa, đúng quyền và không còn mâu thuẫn | `DA_DOI_SOAT`; liên kết phản hồi hợp lệ với đúng sự kiện và lần giao |

Bản ghi lặp nguyên vẹn là nhánh xử lý riêng: thêm lần ghi nhận vào lịch sử nhưng không thay đổi kết quả nghiệp vụ đã có. Nếu các trường khóa khác đi, áp dụng dòng 1 thay vì quy tắc bản sao.

**Phiếu đầu ra sau 09:05** là sản phẩm hành chính hoàn chỉnh của tình huống:

| Trường nghiệm thu | Giá trị cuối tình huống |
|---|---|
| Phạm vi | `CS-MP-01` / `NB-MP-007` / `LK-MP-007` / `CV-MP-007` |
| Sự kiện duy nhất | `SK-MP-007`; cặp tham chiếu `GOI-A` → `GOI-B`; bằng chứng có sẵn `BC-CP-007` |
| Lần giao hiện hành | `PG-007-A` / `HANG-DOI-MP-01` |
| Phản hồi làm căn cứ | `PH-MP-007`, lúc `2030-04-12T09:04:00+07:00`; quyền phản hồi đã đạt theo dữ kiện mẫu |
| Kết quả hiện hành | `DA_DOI_SOAT` với nhãn “Đã đối soát siêu dữ liệu của lần giao này” |
| Bản phản hồi không dùng để đóng | `PH-MP-X`: sai `CV-MP-006`; giữ nguyên bản và lý do loại khỏi phạm vi |
| Ghi nhận lặp | Có biên nhận lúc 09:01 và bản ghi lại lúc 09:05; vẫn một sự kiện và một công việc |
| Ranh giới tài chính | Không thay `TC-MP-007`; không lập thu, hủy hay hoàn từ phản hồi |
| Ranh giới nội dung | Không mở gói, không tạo quyết định cho phép, không thực hiện dịch vụ hay gửi thông báo thật |

**Bốn điểm thiết kế cần giải thích khi bàn giao mô hình:**

1. **Tách sự kiện khỏi lần ghi nhận:** `SK-MP-007` ổn định còn các lần ghi nhận được giữ riêng, vì dữ liệu đến lại không phải nghiệp vụ mới; nhờ đó đếm hồ sơ và truy vết đều đúng.
2. **Ràng buộc lần giao với quyền:** cùng người bệnh nhưng khác `PG` không đủ căn cứ, vì trách nhiệm theo dõi đã có thể chuyển. Quyền phải được kiểm tra theo thời điểm, không theo chức danh chung.
3. **Giữ phản hồi sai ngoài kết quả hiện hành:** không xóa `PH-MP-X`, nhưng cũng không cho nó đóng `CV-MP-007`; như vậy người kiểm tra thấy được lỗi liên kết và căn cứ sửa lỗi.
4. **Không gộp trạng thái khác miền:** đối soát hoàn tất chỉ đổi hồ sơ thông báo, vì nội dung gói, kết quả dịch vụ và viện phí có nguồn quyết định riêng. Nhãn giao diện phải nói rõ giới hạn này.

**Nhánh biên:** nếu tại 09:05 bản ghi lại vẫn mang `SK-MP-007` nhưng khai báo gói thay thế `GOI-C`, phiếu trên không còn được công bố như kết quả không có mâu thuẫn. Giữ cả hai bản, ghi xung đột và đưa hồ sơ về `NGOAI_LE` để đầu mối giả lập đối chiếu; không chọn B hay C theo thời gian đến và không mở nội dung bất kỳ gói nào.

## 7. Nhánh ngoại lệ phải được mô tả riêng

| Nhánh dữ liệu giả lập | Cách ghi nhận đúng trong hồ sơ đối soát | Suy diễn cần ngăn |
|---|---|---|
| Thiếu hoặc không xác minh được `BC-CP-007` | Ghi `NGOAI_LE`, nêu bằng chứng còn thiếu và đầu mối đối chiếu mô phỏng | Tự tạo bằng chứng hoặc coi người gửi có chức danh là đủ |
| Phản hồi đúng sự kiện nhưng sai `GOI-B` | Lưu phản hồi như bằng chứng không khớp; chưa đóng hồ sơ | Đổi mã gói trong sự kiện cho vừa phản hồi |
| Giao việc chuyển từ `PG-007-A` sang `PG-007-B` | Giữ lịch sử hai lần giao; đánh giá phản hồi theo lần giao hiện hành | Dùng phản hồi của A để kết luận B đã đối soát |
| Phản hồi của A đến muộn sau lần giao B | Lưu với A và đánh dấu không đóng được lần giao B | Chọn phản hồi đến sau cùng bất kể nguồn và lần giao |
| Cùng mã sự kiện, khác cặp gói hoặc khác lượt khám | Ghi xung đột dữ liệu, phân công đối chiếu; không tự chọn một bản | Ghi đè bản cũ theo mốc giờ mới hơn |
| Nhiều bên nhận thuộc cùng tình huống giả lập | Theo dõi nghĩa vụ đối soát riêng theo từng bên trong danh sách đã được cho phép | Một phản hồi đại diện cho tất cả các bên |
| Trạng thái đầu vào không rõ còn thuộc phạm vi “chưa cấp phát” | Đánh dấu ngoài giả định, chuyển hồ sơ ngoại lệ cho đầu mối có thẩm quyền trong mô phỏng | Áp dụng tiếp kịch bản này cho trạng thái khác |
| Màn hình chưa cập nhật nhưng nhật ký đã có phản hồi hợp lệ | Đối chiếu bằng chứng và ghi nhận độ trễ hiển thị như một vấn đề riêng | Tạo lại sự kiện hoặc thay đổi tài liệu để làm mới màn hình |

Không mô tả cách xử lý chuyên môn cho các ngoại lệ. Đầu ra của người học là **danh sách khác biệt, bằng chứng và người chịu trách nhiệm đối chiếu**, không phải một quyết định về thuốc.

## 8. Giữ nguyên ranh giới với định danh, kết quả và viện phí

### 8.1. Hồ sơ trùng hoặc lịch trùng

Nếu xuất hiện hồ sơ `NB-MP-007-B` nghi trùng với `NB-MP-007`, thông báo đang xét không có quyền tự gộp hai hồ sơ. Khi chưa có ánh xạ định danh đã được người có thẩm quyền chấp thuận và lưu vết, mọi liên kết không rõ được đánh dấu ngoại lệ. Sau khi nhận ánh xạ có sẵn từ quy trình định danh riêng, hồ sơ đối soát giữ cả tham chiếu ban đầu và tham chiếu đã được xác nhận để truy vết; không xóa dấu vết cũ.

Hai lịch hẹn trùng cũng không phải lý do để chuyển sự kiện sang lượt khám khác. Phải có bằng chứng liên kết từ nguồn phụ trách lượt khám. Điều này ngăn việc “đúng người nhưng sai bối cảnh”.

### 8.2. Kết quả có lịch sử riêng

Giả sử kết quả `KQ-MP-007` có hai mã phiên bản `KQ-A` và `KQ-B`, với quan hệ điều chỉnh đã được xác nhận ở quy trình kết quả. Quan hệ đó không được sửa trong hồ sơ đơn thuốc. Nếu bài kiểm thử cần tham chiếu kết quả, phải chỉ rõ mã phiên bản đã được cung cấp và lưu liên kết lịch sử. Một phản hồi đối soát gói đơn không xác nhận rằng phiên bản kết quả nào đã được bên nhận xem.

### 8.3. Bảng đối chiếu tài chính không đổi vì có phản hồi

Dữ liệu tài chính sau đây thuộc **một khoản dịch vụ độc lập, không phải tiền thuốc**, đã được nguồn tài chính giả lập xác nhận. Không có quy tắc quyền lợi bảo hiểm thực tế trong ví dụ.

| Thành phần của `TC-MP-007` | Số tiền giả lập (VND) |
|---|---:|
| Giá trị ròng khoản dịch vụ | 240.000 |
| Phần người bệnh chịu | 90.000 |
| Phần bên bảo hiểm mô phỏng chịu | 150.000 |
| Đã thu của người bệnh | 90.000 |
| Đã nhận từ bên bảo hiểm mô phỏng | 60.000 |
| Còn phải thu người bệnh | 0 |
| Còn phải thu bên bảo hiểm mô phỏng | 90.000 |

Đối chiếu: `90.000 + 150.000 = 240.000`; tổng tiền đã nhận là `150.000`; khoản còn phải thu là `90.000`. Sự kiện `SK-MP-007` và phản hồi `PH-MP-007` không thay đổi các con số này.

Nếu có một yêu cầu hủy dịch vụ đã thu tiền, hệ thống học tập chỉ liên kết đến hồ sơ hủy/hoàn riêng và chủ sở hữu của hồ sơ đó. Việc có yêu cầu chưa phải bằng chứng hủy hoặc hoàn đã hoàn tất. Không tự giảm khoản phải thu, đổi phần bảo hiểm chịu, lập khoản hoàn hay thu lại chỉ từ phản hồi đối soát gói tài liệu. Khi bài kiểm thử không cung cấp quyết định tài chính riêng, kết luận đúng là **chưa có căn cứ điều chỉnh tài chính**.

## 9. Bằng chứng và lịch sử phục vụ kiểm tra

Cần phân biệt ba nhóm bằng chứng:

1. **Nguồn gốc quan hệ tài liệu:** mã sự kiện, cặp mã gói, tham chiếu bằng chứng cho phép đã có và nguồn cung cấp. Mục đích là biết quan hệ đã được khai báo từ đâu, không phải đọc hoặc chỉnh tài liệu.
2. **Lịch sử công việc:** các lần giao, lần ghi nhận vận chuyển, phản hồi hợp lệ/không hợp lệ, kết quả đối soát và lý do ngoại lệ.
3. **Nhật ký truy cập:** vai trò nào xem hoặc ghi siêu dữ liệu nào, thời điểm và kết quả kiểm tra quyền. Không đồng nhất số dòng log với số sự kiện nghiệp vụ.

HL7 FHIR R4 **Provenance** mô tả nguồn gốc, hoạt động và các chủ thể gắn với việc hình thành một tài nguyên hoặc phiên bản. Tham chiếu có phiên bản giúp tránh nhầm các trạng thái lịch sử. Đây là cơ sở tham khảo cho yêu cầu truy vết trong mô hình học tập, không phải hướng dẫn tạo hay thay đổi đơn. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html).

HL7 FHIR R4 **AuditEvent** phục vụ nhật ký kiểm toán, bao gồm thông tin về truy cập và sự kiện liên quan an toàn dữ liệu. Quyền xem log cần được kiểm soát. Lịch sử xử lý công việc và nhật ký an toàn có mục đích khác nhau, dù có thể liên kết qua cùng mã hồ sơ. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Trong bài tập, sửa một lỗi ghi nhận bằng bản ghi giải thích có liên kết đến bản ghi trước; không âm thầm xóa phản hồi sai hoặc thay lịch sử để báo cáo trông hoàn tất. Quy tắc bảo quản cụ thể do chính sách dữ liệu của hệ thống giả lập xác định.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả trong mô hình | Cách khắc phục yêu cầu |
|---|---|---|
| Chỉ có một trạng thái “đã gửi/đã xong” | Không biết bên nhận đã đối soát hay chưa | Tách bằng chứng vận chuyển và phản hồi nghiệp vụ |
| Dùng mã người bệnh làm khóa duy nhất | Gắn nhầm vào lượt khám hoặc công việc khác | Bắt buộc bộ khóa sự kiện, công việc, lần giao, bối cảnh và cặp gói |
| Gọi mọi phản hồi là “chấp nhận đơn” | Người dùng hiểu nhầm thành quyết định chuyên môn | Dùng nhãn “khớp siêu dữ liệu”, hiện rõ giới hạn |
| Bản ghi trùng tạo thêm hồ sơ | Báo cáo tồn đọng hoặc hoàn tất bị tăng sai | Phân biệt sự kiện nghiệp vụ và lần ghi nhận vận chuyển |
| Lấy phản hồi gần nhất làm kết quả | Phản hồi muộn của bên cũ đóng sai lần giao mới | Kiểm tra phạm vi và quyền phản hồi của lần giao hiện hành |
| Cho tài chính thấy toàn bộ hồ sơ liên quan | Dữ liệu vượt nhu cầu công việc | Tách quyền theo mục đích và chỉ chia sẻ trường cần thiết |
| Tự điều chỉnh viện phí sau đối soát | Lệch phân bổ và mất căn cứ chứng từ | Giữ hồ sơ tài chính độc lập, chỉ đổi khi có bằng chứng thuộc quy trình đó |

## Bài thực hành

Mỗi bài dưới đây là **một bộ dữ liệu độc lập**, bắt đầu lại từ các dữ kiện được nêu trong chính bài đó; không cộng dồn phản hồi, lần giao hoặc ngoại lệ giữa các bài. Chỉ tạo bảng quy tắc, phiếu đối chiếu và tiêu chí nghiệm thu giả lập, không thao tác với đơn hay liên hệ thật.

### Bài 1. Đúng người nhưng sai công việc

**Đầu vào:** `SK-MP-007` thuộc `NB-MP-007`, `LK-MP-007`, `CV-MP-007`; quan hệ đóng kín `GOI-A` → `GOI-B` đã được nguồn giả lập xác nhận bằng `BC-CP-007`. Lần giao `PG-007-A` cho `HANG-DOI-MP-01` còn hiệu lực. Hồ sơ đã có biên nhận kỹ thuật, chưa có phản hồi hợp lệ và chưa vượt hạn kiểm thử. Phản hồi duy nhất `PH-MP-008` có quyền tại lần giao A, khớp mọi trường trên **trừ** `work_item_ref = CV-MP-008`.

**Đầu ra:** lập phiếu gồm trường không khớp, kết luận hợp lệ/không hợp lệ, kết quả chờ của `CV-MP-007` và bằng chứng cần giữ. Viết một tiêu chí Given–When–Then bảo đảm phản hồi này không làm hồ sơ `CV-MP-007` hoàn tất; không tự gắn phản hồi cho `CV-MP-008` vì chưa có dữ kiện về công việc đó.

### Bài 2. Đổi lần giao và phản hồi muộn

**Đầu vào:** ngày giả lập `2030-04-12`, múi giờ `+07:00`, sự kiện `SK-MP-007` thuộc `NB-MP-007`, `LK-MP-007`, `CV-MP-007`; cặp `GOI-A` → `GOI-B`, bằng chứng có sẵn `BC-CP-007` và liên kết đã đạt kiểm tra. Ban đầu A = `PG-007-A` / `HANG-DOI-MP-01`. Lúc 09:02 chuyển trách nhiệm sang B = `PG-007-B` / `HANG-DOI-MP-02`; quyền phản hồi cho lần giao A kết thúc lúc đó. B có biên nhận kỹ thuật lúc 09:03. Lúc 09:04 có `PH-MP-007` khớp A và cặp gói, ghi nhận lúc phản hồi A đã hết quyền; chưa có phản hồi của B. Hạn kiểm thử của B là 09:10; thời điểm đánh giá là 09:05.

**Đầu ra:** lập bảng ba dòng cho lịch sử A, B và công việc hiện hành; nêu lần giao, quyền, căn cứ, kết quả còn chờ. Thêm một tiêu chí ngăn phản hồi muộn của A đóng B. Không đề xuất thao tác cấp phát hay liên hệ thật.

### Bài 3. Giữ ranh giới tài chính

**Đầu vào:** hồ sơ tài chính độc lập `TC-MP-007` thuộc khoản dịch vụ không phải tiền thuốc, có giá trị ròng `240.000 VND`; người bệnh chịu `90.000 VND` và đã trả đủ; bên bảo hiểm mô phỏng chịu `150.000 VND`, mới trả `60.000 VND`. Hồ sơ thông báo `CV-MP-007` có phản hồi đối soát siêu dữ liệu hợp lệ. Sau đó có ghi chú “đã yêu cầu hủy dịch vụ”, nhưng không có bằng chứng hủy hoặc hoàn được xác nhận từ quy trình tài chính riêng. Không có quyết định điều chỉnh phân bổ nào khác.

**Đầu ra:** tính tổng đã nhận, còn phải thu từng bên và tổng còn phải thu; ghi phần từng bên chịu hiện còn căn cứ. Lập danh sách bằng chứng tài chính còn thiếu và một quy tắc kiểm soát ngăn thay đổi số dư chỉ từ phản hồi hay ghi chú; không tự coi ghi chú là quyết định hủy.

### Bài 4. Xung đột định danh và lịch sử kết quả

**Đầu vào:** sự kiện đóng kín `SK-MP-007` tham chiếu `NB-MP-007`, `LK-MP-007`, `CV-MP-007`, lần giao `PG-007-A`, cặp `GOI-A` → `GOI-B` và bằng chứng cho phép có sẵn `BC-CP-007`. Tuy nhiên một bản nhập khác gắn sự kiện đó với `NB-MP-007-B` nghi trùng, chưa có ánh xạ được chấp thuận. Một hồ sơ khác về kết quả `KQ-MP-007` có bản cũ `KQ-A`; thông báo điều chỉnh chỉ ghi `KQ-B`, thiếu liên kết tới `KQ-A` và thiếu tham chiếu bằng chứng điều chỉnh được xác nhận từ nguồn kết quả. Chưa có phản hồi đối soát nào giải quyết được các thiếu hụt này. Bên phụ trách định danh và bên phụ trách quản lý kết quả là hai đầu mối giả lập riêng đã được phân công.

**Đầu ra:** thiết kế sổ ba dòng gồm ngoại lệ định danh, ngoại lệ lịch sử kết quả và ảnh hưởng lên hồ sơ đối soát gói. Mỗi dòng ghi mã liên quan, chủ sở hữu, bằng chứng còn thiếu và điều không được tự làm. Viết hai tiêu chí nghiệm thu bảo toàn lịch sử. Không gộp hồ sơ hoặc ghi đè kết quả trong bài tập.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `work_item_ref` không khớp: nguồn giao việc là `CV-MP-007`, phản hồi ghi `CV-MP-008`. Lưu nguyên `PH-MP-008`, bộ khóa đã đối chiếu, mốc ghi nhận, nguồn và lý do sai công việc; không sửa phản hồi cho khớp. Với dữ kiện chưa quá hạn và không có xung đột khác, `CV-MP-007` vẫn `DA_CO_BIEN_NHAN`, chưa có phản hồi hợp lệ. Tiêu chí: **Given** hồ sơ `CV-MP-007` đang chờ và chỉ có biên nhận, **When** nhận `PH-MP-008` sai công việc, **Then** ghi nhận không hợp lệ và vẫn tìm thấy `CV-MP-007` trong danh sách chờ. Cùng người bệnh không thay thế khóa công việc; dữ kiện không cho phép tự gắn sang công việc khác.

**Bài 2.** Bảng đối chiếu cần có:

| Đối tượng | Quyền và bằng chứng | Kết quả lúc 09:05 |
|---|---|---|
| Lịch sử A | `PG-007-A` / `HANG-DOI-MP-01`; quyền kết thúc 09:02; phản hồi đến 09:04 | Lưu phản hồi muộn, đánh dấu không đủ quyền ở thời điểm phản hồi; không kết luận A đã đối soát hợp lệ |
| Lần giao B | `PG-007-B` / `HANG-DOI-MP-02`; có biên nhận 09:03; chưa có phản hồi; hạn 09:10 | `DA_CO_BIEN_NHAN`, đang chờ trong hạn |
| Công việc hiện hành | `CV-MP-007` đang thuộc B | Chưa `DA_DOI_SOAT`; căn cứ hoàn tất phải thuộc B và đạt kiểm tra quyền |

Tiêu chí: **Given** B là lần giao hiện hành, **When** phản hồi ghi A đến sau lúc A hết quyền, **Then** lưu phản hồi vào lịch sử A cùng lý do không hợp lệ, không thay phản hồi của B và không đóng công việc. Việc đến muộn không khôi phục quyền đã kết thúc; cũng không được đổi `PG` trên phản hồi.

**Bài 3.** Phần người bệnh chịu vẫn `90.000 VND`, bên bảo hiểm mô phỏng vẫn `150.000 VND`; tổng là `240.000 VND`. Tổng đã nhận = `90.000 + 60.000 = 150.000 VND`. Người bệnh còn phải trả `90.000 − 90.000 = 0 VND`; bảo hiểm mô phỏng còn phải trả `150.000 − 60.000 = 90.000 VND`; tổng còn phải thu `90.000 VND`. Chưa có căn cứ ghi hoàn đã chi hoặc giảm nghĩa vụ. Cần tham chiếu hồ sơ hủy được xác nhận, phạm vi dịch vụ/giá trị và phân bổ được nguồn tài chính cho phép điều chỉnh, cùng bằng chứng hoàn thực tế nếu kết luận đã hoàn tiền. Đây là các bằng chứng riêng, không phải thao tác phải tự thực hiện trong bài. Quy tắc: phản hồi siêu dữ liệu hoặc ghi chú yêu cầu không được sinh bút toán; chỉ hồ sơ tài chính có thẩm quyền mới cung cấp căn cứ thay đổi.

**Bài 4.** Sổ ngoại lệ có thể trình bày:

| Ngoại lệ / ảnh hưởng | Chủ sở hữu giả lập | Còn thiếu và giới hạn |
|---|---|---|
| Hai định danh `NB-MP-007` / `NB-MP-007-B` gắn cùng `SK-MP-007` | Đầu mối định danh | Ánh xạ đã được người có thẩm quyền chấp thuận, phạm vi liên kết và vết quyết định; không tự gộp hoặc xóa mã cũ |
| `KQ-MP-007`: thông báo `KQ-B` thiếu lịch sử về `KQ-A` | Đầu mối quản lý kết quả | Quan hệ phiên bản, nguồn và tham chiếu bằng chứng điều chỉnh đã được xác nhận; không tự nối B vào A hoặc ghi đè A |
| `CV-MP-007` có xung đột định danh đầu vào | Điều phối hồ sơ đối soát | Tham chiếu kết quả xử lý định danh được cung cấp từ nguồn phụ trách; giữ `NGOAI_LE`, không tự đổi người bệnh hay dùng phản hồi gói để xác nhận lịch sử kết quả |

Tiêu chí 1: **Given** chưa có ánh xạ định danh được chấp thuận, **When** nhập bản thứ hai khác mã người bệnh cho cùng sự kiện, **Then** giữ hai bản và xung đột, không gộp, không công bố hồ sơ đối soát đã hoàn tất. Tiêu chí 2: **Given** còn thiếu liên kết phiên bản kết quả, **When** ghi nhận `KQ-B`, **Then** giữ `KQ-A`, ghi thiếu bằng chứng ở hồ sơ kết quả riêng và không dùng phản hồi gói để xóa ngoại lệ kết quả. Hai ngoại lệ có chủ sở hữu khác nhau; xử lý xong một ngoại lệ không tự giải quyết ngoại lệ còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Biên nhận kỹ thuật và phản hồi đối soát nghiệp vụ chứng minh hai điều gì khác nhau?
2. Vì sao `GOI-B` không tự được xem là gói thay thế chỉ vì chữ B đứng sau chữ A?
3. Mã lịch hẹn có thể thay mã lượt khám trong bộ khóa đối soát không? Vì sao?
4. Khi đổi bên phụ trách, điều gì xảy ra nếu báo cáo chỉ chọn phản hồi đến sau cùng?
5. Vì sao nhật ký truy cập không thay thế được bằng chứng nguồn gốc quan hệ phiên bản?
6. Hồ sơ `DA_DOI_SOAT` cho phép kết luận gì về quyền lợi bảo hiểm hoặc tính phù hợp chuyên môn của nội dung gói?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Biên nhận chứng minh đã ghi nhận ở lớp vận chuyển mô phỏng; phản hồi hợp lệ chứng minh bên được giao đã đối soát đúng sự kiện và bộ khóa. Hai lớp trả lời hai câu hỏi khác nhau nên không dùng “đã gửi” thay cho “đã đối soát”.
2. Mã gói là nhãn đóng kín, không mang thứ tự nghiệp vụ có thẩm quyền. Quan hệ thay thế phải đến từ sự kiện và bằng chứng cho phép có sẵn; thiếu bằng chứng thì ghi ngoại lệ, không suy ra từ tên.
3. Không. Lịch hẹn là kế hoạch, lượt khám là bối cảnh vận hành; một hồ sơ có thể có nhiều lịch và lượt khám. Đổi khóa này có thể khiến phản hồi đúng người nhưng sai bối cảnh vẫn được chấp nhận.
4. Phản hồi muộn của lần giao cũ có thể đóng nhầm lần giao mới, dù bên đang phụ trách chưa đối soát. Phải kiểm tra lần giao, hàng đợi và quyền tại thời điểm phản hồi thay vì chỉ sắp xếp theo thời gian đến.
5. Nhật ký truy cập cho biết vai trò nào đã truy cập hoặc ghi nhận gì; bằng chứng nguồn gốc giải thích quan hệ và phiên bản đến từ nguồn nào. Một người đã xem bản ghi không chứng minh quan hệ thay thế đó đã được nguồn có thẩm quyền xác nhận.
6. Không kết luận được hai điều này. Trạng thái chỉ áp dụng cho đối soát siêu dữ liệu của lần giao; quyền lợi và phân bổ thuộc nguồn tài chính riêng, còn nội dung gói nằm ngoài phạm vi bài. Vì vậy không mở rộng trạng thái thành phê duyệt, thu/hoàn hoặc cho phép cấp phát.

</details>

## Checklist trước khi xuất bản

- [ ] Đầu vào chỉ có mã gói đóng kín và bằng chứng cho phép có sẵn; không chứa nội dung đơn, dữ liệu thật hay thao tác chuyên môn.
- [ ] Mỗi bản ghi phân biệt được hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và công việc; không dùng một mã thay mã khác.
- [ ] Bộ khóa kiểm thử có sự kiện, công việc, lần giao, hàng đợi và cặp gói; có ca sai một trường bị loại.
- [ ] Tình huống có biên nhận nhưng chưa phản hồi vẫn hiển thị đang chờ; hạn kiểm thử được xác định trong dữ liệu khi cần xét quá hạn.
- [ ] Có ca phản hồi sai quyền hoặc đến sau khi đổi lần giao; phản hồi cũ không đóng lần giao hiện hành.
- [ ] Bản sao nguyên vẹn không tăng số sự kiện nghiệp vụ; cùng mã nhưng khác khóa tạo ngoại lệ có bằng chứng.
- [ ] Mẫu đầu ra chỉ ghi `DA_DOI_SOAT` khi đủ bằng chứng, đúng quyền và không còn xung đột chưa xử lý; nhãn nêu rõ “siêu dữ liệu”.
- [ ] Phản hồi không hợp lệ và lịch sử lần giao được giữ có lý do; không xóa hoặc chỉnh bản gốc để báo cáo hoàn tất.
- [ ] Quyền xem dữ liệu của điều phối, bên nhận, tài chính và kiểm toán được kiểm thử theo mục đích, cơ sở và công việc.
- [ ] Nghi trùng hồ sơ và thiếu liên kết phiên bản kết quả có chủ sở hữu riêng; không tự gộp, nối phiên bản hoặc ghi đè.
- [ ] Số liệu giả lập tài chính cộng khớp từng bên; ghi chú yêu cầu hủy/hoàn không làm đổi nghĩa vụ hoặc chứng minh đã hoàn.
- [ ] Toàn bộ sản phẩm chỉ là dữ liệu học tập; không có thông báo, yêu cầu, giao dịch hay liên hệ thật phát sinh.

## Kết luận

Một hồ sơ theo dõi thông báo chỉ hoàn tất khi có bằng chứng đúng bên, đúng lần giao, đúng sự kiện và đúng cặp mã gói đã được cho phép từ trước. Trạng thái kỹ thuật không thay thế phản hồi nghiệp vụ; phản hồi nghiệp vụ không thay thế thẩm quyền chuyên môn. Dữ liệu định danh, lịch hẹn, lượt khám, chỉ định, kết quả và tài chính phải giữ ranh giới cùng lịch sử riêng.

Sản phẩm của bài học là mô hình đối soát và bộ bằng chứng mô phỏng. Không có tài liệu đơn được chỉnh sửa, không có quyết định điều trị, không có hoạt động cấp phát và không có thông điệp gửi đến người hoặc tổ chức thật.

## Tài liệu tham khảo

1. [HL7 FHIR R4 — Task, Scope and Usage / Boundaries and Relationships](https://hl7.org/fhir/R4/task.html). Tra cứu việc tách trạng thái công việc, bên phụ trách và đối tượng được tham chiếu; không đồng nhất trạng thái công việc với trạng thái tài liệu.
2. [HL7 FHIR R4 — Provenance, Scope and Usage / Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html). Tra cứu nguồn gốc, chủ thể, hoạt động và tham chiếu phiên bản để kiểm tra lịch sử của quan hệ tài liệu có sẵn.
3. [HL7 FHIR R4 — AuditEvent, Scope and Usage / Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký an toàn, truy cập dữ liệu và giới hạn quyền xem log; phân biệt nhật ký truy cập với bằng chứng nguồn gốc.

Các trang chính thức trên đã được đối chiếu cho mục đích học tập. Bộ trạng thái tiếng Việt, bảng quyết định và mã giả lập trong bài là thiết kế minh họa, không phải bộ mã FHIR, hướng dẫn tích hợp thực tế hoặc quy trình chuyên môn y tế.
