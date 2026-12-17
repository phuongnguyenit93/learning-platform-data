# Chuẩn bị ra viện khi còn hồ sơ, kết quả hoặc công nợ chưa hoàn tất

> **Trọng tâm bài học:** Thiết kế gói bàn giao hành chính để giấy tờ, kết quả và công nợ tiếp tục được theo dõi độc lập, kể cả khi các nhánh chưa hoàn tất cùng lúc. **Nguyên tắc cốt lõi:** mỗi việc còn mở phải có đầu mối, bằng chứng nhận trách nhiệm và điều kiện hoàn tất theo đúng đối tượng; bản kê chỉ phản ánh trạng thái theo thời điểm, không thay thế dữ liệu nguồn.

> **Phạm vi nghiệp vụ:** Bài học mô hình hóa việc chuẩn bị giấy tờ, bàn giao trách nhiệm xử lý tồn đọng và đối chiếu viện phí trong vận hành nội trú. Mọi định danh, số tiền, mốc thời gian và quy tắc phân bổ dưới đây đều giả lập. Quyết định chuyên môn được coi là đầu vào có thẩm quyền từ một quy trình ngoài phạm vi bài; không phân tích tiêu chí, thời điểm hay lời khuyên ra viện, chẩn đoán hoặc điều trị. Trạng thái hồ sơ, kết quả, bảo hiểm hay công nợ tuyệt đối không được dùng để giữ người bệnh, giữ lại giấy tờ/quyền tiếp cận thông tin, ngừng chăm sóc hoặc tự quyết định cho ra viện.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt nội trú, chỉ định, kết quả và tài khoản viện phí trong một gói bàn giao.
- Lập danh sách tồn đọng có chủ sở hữu, hạn xử lý hành chính, bằng chứng tiếp nhận và cơ chế chuyển trách nhiệm.
- Tách việc cập nhật giấy tờ, kết quả và công nợ khỏi sự kiện chuyên môn, kể cả khi các nhánh hoàn tất không cùng lúc.
- Kiểm chứng một dịch vụ đã thu tiền rồi hủy bằng cả bút toán điều chỉnh và giao dịch hoàn tiền riêng biệt.
- Truy vết phiên bản tài liệu/kết quả đã phát hành, kiểm soát quyền xem và phát hiện gửi trùng, gửi nhầm hoặc chưa có xác nhận nhận việc.

## 1. Vấn đề cần giải quyết

Một lượt nội trú có thể gắn với nhiều dòng công việc có vòng đời khác nhau: giấy tờ đang bổ sung chữ ký, dịch vụ chưa có bản kết quả được phát hành, khoản hoàn tiền đang chuyển và khoản phải thu từ bên bảo hiểm giả lập chưa được đối chiếu xong. Nếu gom tất cả vào một ô “đã ra viện”, các việc còn lại dễ biến mất khỏi hàng đợi. Nếu bắt tất cả cùng đạt “hoàn tất” mới xử lý được hành chính, phần mềm lại có thể biến công nợ thành rào cản đối với người bệnh.

Thiết kế đúng ở đây là **giữ từng dòng công việc nhìn thấy được, có người nhận và có bằng chứng hoàn thành**. Màn hình hành chính phải mô tả những gì đã biết, không suy ra tình trạng chuyên môn từ dữ liệu giấy tờ hoặc tiền.

## 2. Không dùng một trạng thái thay cho mọi sự thật

Cụm “chưa hoàn tất” phải luôn đi kèm đối tượng và lý do. “Chưa hoàn tất thu hồi công nợ bảo hiểm” khác “chưa có chữ ký trên tài liệu hành chính”; cả hai đều không phải đánh giá về người bệnh.

### 2.1. Tách các lớp thông tin

| Lớp | Câu hỏi nghiệp vụ được trả lời | Không được suy ra |
|---|---|---|
| Tham chiếu sự kiện chuyên môn ngoài phạm vi | Đã nhận sự kiện nào, từ nguồn có thẩm quyền nào, phiên bản nào? | BA tự xác nhận có đủ điều kiện ra viện hay không |
| Sự kiện hiện diện do hệ thống nguồn xác nhận | Lượt nội trú có sự kiện thực tế nào được ghi nhận và vào lúc nào? | Người bệnh đã rời cơ sở chỉ vì đã in giấy hoặc thanh toán |
| Gói bàn giao hành chính | Đã lập bản kê nào, bàn giao phiên bản nào, còn hạng mục nào có người nhận? | Mọi kết quả đã hoàn tất hoặc mọi bên đã trả tiền |
| Hồ sơ và kết quả | Tài liệu nào còn thiếu, ai phụ trách; phiên bản nào đã được phép phát hành? | Nhân viên hành chính tự ký, tự diễn giải hoặc sửa kết quả |
| Tài chính | Khoản thu/hoàn nào đã thực hiện; bên nào chịu bao nhiêu theo dữ liệu giả lập? | Thu đủ tiền là căn cứ ra viện; còn nợ là căn cứ giữ người |

Một nhãn tổng hợp có thể giúp tìm việc, nhưng phải hiển thị riêng các lớp trên. Không đặt tên nút “Cho phép ra viện” trên màn hình đối chiếu tiền. Có thể dùng “Ghi nhận bản kê hành chính” hoặc “Bàn giao danh sách việc còn mở”.

### 2.2. Nguyên tắc không suy diễn

- Thiếu tham chiếu sự kiện ngoài phạm vi thì hiển thị “chưa nhận dữ liệu từ nguồn”, tạo việc kiểm tra tích hợp; không gán kết luận chuyên môn và không tự phát sinh sự kiện ra viện.
- Có thông báo mới từ nguồn có thẩm quyền thì lưu bản mới cùng liên kết tới bản trước. Bộ phận hành chính không tự thay đổi nội dung quyết định đó.
- Có khoản phải thu thì tiếp tục quản lý khoản phải thu trong sổ riêng; không đặt điều kiện thanh toán lên quyền tiếp cận giấy tờ hoặc lên việc rời cơ sở.
- Quá hạn tác vụ nghĩa là cần nhắc người chịu trách nhiệm xử lý công việc. Hạn đó không cho biết việc chờ kết quả có an toàn về chuyên môn hay không.

## 3. Nhận diện đúng các đối tượng

Trong bài này, tất cả mã có chữ `SIM` là dữ liệu học tập, không tham chiếu hồ sơ thật.

| Đối tượng | Mã ví dụ | Vai trò và quan hệ |
|---|---|---|
| Người bệnh giả lập | `P-SIM-2509` | Chủ thể của các bản ghi; không dùng tên hoặc số điện thoại làm khóa liên kết |
| Hồ sơ người bệnh | `REC-SIM-A` | Bản ghi định danh đang được xác nhận dùng cho lượt nội trú |
| Hồ sơ nghi trùng | `REC-SIM-B` | Đang chờ kiểm tra; không mặc nhiên là cùng người với `REC-SIM-A` |
| Lịch hẹn | `APT-SIM-01`, `APT-SIM-02` | Hai bản ghi lịch cần rà soát khả năng trùng; không phải hai lượt nội trú |
| Lượt nội trú | `IP-SIM-2509` | Ngữ cảnh cho dịch vụ, tài liệu và công nợ; không đổi mã chỉ vì còn nợ |
| Chỉ định/yêu cầu dịch vụ | `ORD-SIM-02` | Yêu cầu đã tồn tại từ quy trình có thẩm quyền; bài chỉ theo dõi trạng thái vận hành |
| Kết quả | `RES-SIM-02` | Có liên kết tới chỉ định và lượt; có thể chưa phát hành hoặc có nhiều phiên bản |
| Tài liệu hành chính | `DOC-SIM-09` | Tài liệu thành phần trong gói `PACK-SIM-01`, không chứa hướng dẫn chăm sóc hoặc kết luận chuyên môn |
| Tài khoản viện phí | `ACC-SIM-2509` | Liên kết phí, điều chỉnh, tiền thu, tiền hoàn và phần trách nhiệm từng bên |
| Tác vụ tồn đọng | `TASK-SIM-*` | Giao cho một vai trò chịu trách nhiệm xử lý đối tượng cụ thể |

**Ranh giới cần giữ:** hồ sơ là lớp định danh; lịch hẹn là kế hoạch; lượt nội trú là lần tương tác được quản lý; chỉ định là yêu cầu; kết quả là đầu ra. Một kết quả không được gắn sang lịch hẹn khác chỉ để làm sạch danh sách chờ.

Đối với hồ sơ nghi trùng, tạo hồ sơ rà soát riêng. Chỉ sau khi người có thẩm quyền xác minh, phê duyệt mới cập nhật liên kết theo cơ chế gộp có lưu vết. Giữ mã nguồn cũ, người phê duyệt và lịch sử tài liệu đã phát hành. Không gộp tự động theo tên giống nhau, khoản nợ giống nhau hoặc mong muốn đóng gói bàn giao nhanh hơn.

## 4. Sổ tồn đọng là cam kết công việc, không phải ghi chú tự do

Danh sách “còn thiếu giấy, chờ kết quả, còn nợ” không đủ để vận hành. Mỗi mục cần trả lời được ai làm, làm trên bản nào, ai nhận và bằng chứng nào chứng minh xong.

### 4.1. Dữ liệu tối thiểu

| Nhóm trường | Nội dung cần có |
|---|---|
| Định danh | Mã việc, mã lượt, mã đối tượng, phiên bản đối tượng tại thời điểm lập |
| Phân loại | Hồ sơ, kết quả, tài chính hoặc kiểm tra định danh; lý do còn mở |
| Trách nhiệm | Đơn vị sở hữu, vai trò nhận chính, người/nhóm nhận thay, thời điểm chấp nhận |
| Mốc công việc | Thời điểm tạo, hạn xử lý hành chính giả lập, thời điểm cập nhật, thời điểm hoàn tất |
| Phụ thuộc | Việc nào đang chờ sự kiện nào từ hệ thống nguồn; không suy từ “chưa gửi” thành “chưa tồn tại” |
| Bằng chứng | Tham chiếu phê duyệt, bản tài liệu, giao dịch tiền hoặc xác nhận nhận việc phù hợp |
| Bàn giao | Kênh được phép, đối tượng nhận, phạm vi chia sẻ, mã lần gửi và xác nhận tiếp nhận |
| Lưu vết | Người thao tác, lý do, giá trị trước/sau và liên kết sự kiện điều chỉnh |

Mỗi việc có một đầu mối chính. Một nhóm có thể thực hiện, nhưng “cả khoa biết rồi” không thay cho việc nhận trách nhiệm được ghi nhận.

### 4.2. Vòng đời tác vụ hành chính

Các nhãn sau là **mã thiết kế riêng của tình huống**, không phải mã FHIR và không áp dụng cho trạng thái chuyên môn:

```text
Mới lập → Chờ nhận → Đã nhận → Đang xử lý → Đã hoàn tất
                         ↘ Chờ nguồn → Đang xử lý
Chờ nhận → Từ chối có lý do → Phân công lại
Đã hoàn tất → Mở lại bằng sự kiện mới có lý do và liên kết bằng chứng mới
```

- “Đã phân công” chưa đồng nghĩa “đã nhận”. Khi người nhận từ chối hoặc vắng mặt, đầu mối đang sở hữu phải theo dõi việc phân công lại; không để việc rơi vào khoảng trống.
- “Chờ nguồn” vẫn phải có chủ sở hữu, nguồn đang chờ và mốc kiểm tra tiếp theo.
- “Đã gửi” là trạng thái của lần gửi. Chỉ đánh dấu hoàn thành tác vụ cần tiếp nhận khi có bằng chứng tiếp nhận phù hợp.
- Không xóa tác vụ vì người bệnh đã rời cơ sở hoặc vì lượt đã đổi trạng thái ở hệ thống nguồn.

FHIR R4 `Task` là một tham khảo cho việc theo dõi tiến trình hoạt động; cách phân công và mã nội bộ trong bài là lựa chọn thiết kế, không phải một hồ sơ triển khai FHIR hoàn chỉnh. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html).

## 5. Quy trình chuẩn bị và bàn giao hành chính

### Bước 1. Xác lập phạm vi và nguồn dữ liệu

Nhân viên hành chính mở đúng `IP-SIM-2509`, kiểm tra định danh đã được xác nhận và các tham chiếu liên quan. Hệ thống chỉ hiển thị mã/phiên bản sự kiện chuyên môn từ nguồn được cấu hình; không đọc nội dung đó để sinh quy tắc tự động ra viện.

Lập danh mục tài liệu dựa trên cấu hình nghiệp vụ hành chính của cơ sở giả lập. Cấu hình này cần được đơn vị có thẩm quyền xác nhận khi triển khai thật; bài học không đưa ra danh mục giấy tờ bắt buộc theo pháp luật.

### Bước 2. Tạo ảnh chụp trạng thái

Bản kê `PACK-SIM-01/v1` lưu thời điểm chụp và phiên bản của các đối tượng đã thấy. Tài liệu đang thiếu chữ ký phải hiện đúng là chưa có bản được phép phát hành. Kết quả đang chờ phải hiện trạng thái nguồn tương ứng, không gắn nội dung giả hoặc đánh dấu “đã trả”.

Ảnh chụp giúp trả lời “lúc bàn giao đã biết gì”. Nó không đóng băng các tác vụ còn mở và không làm mất cập nhật sau đó.

### Bước 3. Tách các nhánh xử lý

```mermaid
flowchart TD
    A["Thông tin nguồn có thẩm quyền và đúng mã lượt"] --> B["Lập bản kê trạng thái hành chính"]
    B --> C["Giấy tờ: phân công bổ sung và kiểm soát phiên bản"]
    B --> D["Kết quả: giao đầu mối theo dõi metadata và phát hành"]
    B --> E["Viện phí: đối chiếu phí, phân bổ, thu và hoàn"]
    C --> F["Người nhận xác nhận việc còn mở"]
    D --> F
    E --> F
    F --> G["Lưu gói bàn giao và bằng chứng tiếp nhận"]
    G --> H["Tiếp tục hàng đợi tồn đọng độc lập"]
    H --> I["Cập nhật phiên bản và dấu vết theo từng nhánh"]
```

Sơ đồ chỉ nói về luồng công việc hành chính. Nút bàn giao không phải cửa kiểm soát quyền ra viện. Nếu một đầu mối chưa nhận, giao diện cảnh báo và chuyển cấp trách nhiệm hành chính; không dùng cảnh báo này để cản người bệnh hoặc suy diễn quyết định chuyên môn.

### Bước 4. Ghi nhận sự kiện thực tế từ nguồn tương ứng

Thời điểm tạo bản kê, thời điểm in tài liệu, thời điểm có sự kiện kết thúc lượt và thời điểm thanh toán có thể khác nhau. Lưu từng thời điểm với nguồn riêng. Không tự lấy thời điểm thu tiền làm thời điểm rời cơ sở; không kéo dài lượt nội trú chỉ để giữ khoản phải thu.

Nếu sự kiện nguồn đến muộn, lưu cả thời điểm sự kiện có hiệu lực và thời điểm hệ thống tiếp nhận. Nếu hai nguồn mâu thuẫn, tạo yêu cầu đối chiếu, giữ lịch sử và hiển thị rõ điều đang chưa chắc chắn. Không tự chọn bản có lợi cho việc đóng sổ.

### Bước 5. Theo dõi đến từng bằng chứng hoàn tất

Hàng đợi còn hoạt động sau bàn giao. Công việc hồ sơ đóng bằng tài liệu/phiên bản phù hợp; công việc trả kết quả đóng bằng bằng chứng phát hành và tiếp nhận theo quy trình được duyệt; công việc hoàn tiền đóng bằng giao dịch thực hiện thành công và đối chiếu. Một dấu tích chung không thay thế ba loại bằng chứng khác nhau.

## 6. Hồ sơ chưa xong và kết quả phát hành sau: quản lý phiên bản

### 6.1. Tách tài liệu đang soạn khỏi bản đã bàn giao

Giả sử `DOC-SIM-09/v1` là bản nháp chưa có phê duyệt hành chính. Bản kê phải chỉ rõ tình trạng này; không trình bày bản nháp như bản hoàn chỉnh. Khi có `v2` được phê duyệt, ghi người phê duyệt, thời điểm và quan hệ thay thế. Lịch sử vẫn chứng minh tại thời điểm tạo `PACK-SIM-01/v1`, tài liệu đang ở `v1`.

Không sửa ngầm tệp từng phát hành dưới cùng một mã phiên bản. Nếu nội dung hành chính được bổ sung sau bàn giao, tạo phiên bản mới hoặc phụ lục theo quy trình đã được xác nhận; giữ liên kết với phiên bản trước và cập nhật danh sách bên đã nhận khi cần.

`DocumentReference` trong FHIR R4 cung cấp metadata và quan hệ giữa các tài liệu, trong đó có quan hệ thay thế/bổ sung. Đây là tham khảo để thiết kế chỉ mục tài liệu; bản kê nội bộ không tự trở thành tài liệu FHIR hợp lệ chỉ vì có trường `version`. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html).

### 6.2. Chỉ theo dõi metadata của kết quả

Ví dụ `RES-SIM-02` được ghi nhận “chưa có bản phát hành” tại ảnh chụp đầu. Tác vụ `TASK-SIM-RES` giao cho đầu mối được ủy quyền của đơn vị phát hành theo dõi trạng thái và hoàn tất việc chuyển giao đúng kênh. Nhân viên tài chính chỉ cần biết trạng thái vận hành cần thiết để đối chiếu, không cần nội dung kết quả.

Khi nguồn phát hành bản `RES-SIM-02/v1`, lưu:

- Mã chỉ định gốc và mã lượt; phiên bản được phát hành.
- Nguồn, người có thẩm quyền phê duyệt, thời điểm phát hành.
- Danh sách đối tượng được phép nhận và căn cứ chia sẻ được kiểm tra tại thời điểm gửi.
- Mã lần gửi, kênh, trạng thái chuyển phát và xác nhận tiếp nhận theo quy trình được duyệt.

Nếu nguồn thay `v1` bằng `v2`, phần mềm lưu quan hệ `v2` thay `v1`, lý do được nguồn cung cấp và lịch sử những nơi đã nhận `v1`. Đầu mối có thẩm quyền xử lý việc thông báo/tiếp nhận bản thay thế theo quy trình chuyên môn ngoài bài. Bài không suy diễn ý nghĩa của thay đổi, mức độ khẩn hay hành động chăm sóc từ trạng thái phiên bản.

FHIR R4 `Provenance` hỗ trợ mô tả nguồn gốc của một phiên bản được tạo hoặc sửa. `AuditEvent` phục vụ ghi dấu các sự kiện truy cập và thao tác. Trong thiết kế nội bộ, cần cả dấu vết nguồn gốc phiên bản lẫn dấu vết ai đã xem/gửi bản đó. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 7. Công nợ chưa hoàn tất: tách phí, phân bổ và dòng tiền

### 7.1. Ba lớp sổ phải đối chiếu riêng

1. **Phí và điều chỉnh:** dịch vụ nào phát sinh phí, dòng nào bị hủy, số tiền ròng của lượt.
2. **Phần trách nhiệm:** người bệnh và bên bảo hiểm/bảo trợ giả lập chịu bao nhiêu theo căn cứ phân bổ đã được xác nhận trong tình huống.
3. **Dòng tiền và phân bổ thu:** tiền thực nhận từ ai, được ghi cho khoản nào, tiền hoàn đã chi hay mới đề nghị.

Tài khoản không tất toán không có nghĩa lượt nội trú còn diễn ra. Ngược lại, lượt đã có sự kiện kết thúc từ nguồn không làm biến mất khoản phải thu. FHIR R4 `Account` là tham khảo về tài khoản liên kết trách nhiệm tài chính; tính số dư và phân bổ chi tiết vẫn là công việc của hệ thống thanh toán. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html).

Tất cả số tiền trong phần sau là đồng Việt Nam giả lập, ghi theo số nguyên đồng, không có thuế hoặc chiết khấu phát sinh. Tỷ lệ chia theo từng dòng chỉ là dữ kiện bài tập, không phải mức hưởng bảo hiểm thật.

### 7.2. Hủy dịch vụ đã thu tiền phải có hai dấu vết

Yêu cầu hủy từ nguồn có thẩm quyền xác nhận dịch vụ `ORD-SIM-03` chưa thực hiện. Nhân viên tài chính không tự hủy chỉ định chuyên môn; họ xử lý tác động tài chính trên căn cứ sự kiện đã được phê duyệt.

- Ghi điều chỉnh giảm phí liên kết đúng dòng phí gốc, người phê duyệt và lý do.
- Tạo nghĩa vụ hoàn tiền cho đúng người nộp/đối tượng nhận đã được kiểm tra theo quy trình giả lập.
- Chỉ ghi tiền hoàn đã chi khi có giao dịch thành công. Lệnh hoàn đang chờ không phải tiền đã ra khỏi quỹ.
- Giữ giao dịch thu ban đầu và liên kết giao dịch hoàn; không xóa biên nhận cũ để làm như chưa từng thu.
- Cùng một yêu cầu gửi lại không được tạo hai điều chỉnh hoặc hai khoản hoàn. Khóa chống lặp phải gắn với nghiệp vụ và dòng gốc.

Nếu không đủ căn cứ hủy tài chính, chuyển việc cho đơn vị có thẩm quyền xác minh; không tự xóa dòng phí. Việc xác minh khoản tiền không được biến thành rào cản đối với người bệnh.

### 7.3. Bảo hiểm chưa chi trả không mặc nhiên thành nợ người bệnh

Phân biệt “đã gửi hồ sơ thanh toán”, “đã được tiếp nhận”, “đã xác nhận phần trách nhiệm” và “đã nhận tiền”. Nếu chỉ có bằng chứng gửi, không thể trình bày là đã thu.

Khoản đang tranh chấp phải có trạng thái và chủ sở hữu riêng. Nếu bên bảo hiểm thay đổi thông tin, tạo yêu cầu đối chiếu với phiên bản căn cứ và người phê duyệt; không tự đẩy chênh lệch sang người bệnh. Chỉ cập nhật phần trách nhiệm khi quy trình có thẩm quyền xác nhận, đồng thời giữ bản phân bổ cũ để truy vết.

## 8. Sản phẩm mẫu: gói bàn giao cho một lượt còn việc mở

### 8.1. Dữ kiện đầu vào

Ngày giả lập `T0`, bộ phận hành chính nhận tham chiếu `EXT-SIM-09/v1` từ quy trình có thẩm quyền, không có nội dung chuyên môn trong dữ liệu bài tập. Lượt cần lập bản kê là `IP-SIM-2509`, gắn với `REC-SIM-A` đã được xác nhận cho lượt này.

Tại thời điểm chụp trạng thái:

- `DOC-SIM-09/v1` là tài liệu hành chính còn chờ phê duyệt, chưa bàn giao như bản hoàn chỉnh.
- `RES-SIM-02` chưa có bản phát hành từ nguồn; chỉ định tương ứng không bị hủy và khoản phí của dịch vụ này không tự đổi vì kết quả đang chờ.
- `ORD-SIM-03` có sự kiện hủy hợp lệ xác nhận chưa thực hiện; đã thu toàn bộ phần người bệnh trước đó.
- `REC-SIM-B` nghi trùng với hồ sơ hiện tại nhưng chưa được phê duyệt gộp. Lịch sử tài liệu và tiền của lượt vẫn giữ liên kết gốc.
- `APT-SIM-01` và `APT-SIM-02` cùng gắn một yêu cầu lịch giả lập bị gửi lặp. Đây là công việc kiểm tra trùng lịch riêng, không phải căn cứ tạo hoặc xóa lượt nội trú. Bài không chỉ định thời điểm tái khám hay chăm sóc.

Sổ ban đầu của `ACC-SIM-2509`:

| Dòng phí | Nội dung vận hành giả lập | Phí gốc | Người bệnh chịu | Bảo hiểm giả lập chịu |
|---|---|---:|---:|---:|
| `CHG-SIM-01` | Khoản phí nội trú đã được xác nhận từ nguồn | 2.000.000 | 800.000 | 1.200.000 |
| `CHG-SIM-02` | Dịch vụ còn chờ bản kết quả phát hành | 1.500.000 | 600.000 | 900.000 |
| `CHG-SIM-03` | Dịch vụ có yêu cầu hủy hợp lệ, chưa thực hiện | 500.000 | 500.000 | 0 |
| `CHG-SIM-04` | Dịch vụ có trạng thái vận hành hoàn tất | 1.000.000 | 400.000 | 600.000 |
| **Tổng trước điều chỉnh** | | **5.000.000** | **2.300.000** | **2.700.000** |

Dữ kiện tài chính bổ sung:

- Người bệnh đã nộp `2.300.000`, có giao dịch thu `RCPT-SIM-P01`.
- Bên bảo hiểm giả lập đã có căn cứ xác nhận trách nhiệm `2.700.000` trong bài, mới chuyển `1.000.000`, giao dịch `RCPT-SIM-B01`. Đây là khoản phải thu đã xác nhận nhưng còn chờ thu/đối chiếu, không phải hồ sơ đang chờ xét duyệt quyền lợi.
- Khoản thu bảo hiểm được phân bổ `1.000.000` vào phần trách nhiệm của `CHG-SIM-01`. Chưa có khoản thu bảo hiểm nào khác.
- Khoản hoàn `500.000` cho dòng hủy mới ở bước đề nghị, chưa chi tại ảnh chụp ban đầu.

Để không trộn ảnh quá khứ với cập nhật sau đó, dùng ba mốc sự kiện giả lập: `T0` là lúc chụp dữ liệu trước khi ghi điều chỉnh; `T1` là sau khi ghi `ADJ-SIM-03` nhưng chưa hoàn tiền; `T2` là sau khi hoàn thành công. Chúng chỉ là thứ tự sự kiện hành chính, không thể hiện thời điểm hay tiêu chí ra viện.

### 8.2. Lập các việc còn mở

Các hạn dưới đây chỉ đo thời gian xử lý hành chính trong môi trường giả lập, không phải thời hạn lâm sàng, thời gian chờ kết quả an toàn hoặc quy định pháp luật.

| Mã việc | Đối tượng | Đầu mối chính | Bằng chứng nhận việc/hoàn tất | Mốc theo dõi giả lập |
|---|---|---|---|---|
| `TASK-SIM-DOC` | `DOC-SIM-09/v1` | Nhóm quản lý tài liệu | Xác nhận nhận; sau đó bản được phê duyệt và dấu vết bàn giao | Kiểm tra lại ở `T0 + 1 ngày làm việc` |
| `TASK-SIM-RES` | `RES-SIM-02` | Đầu mối đơn vị phát hành | Nhận việc; bằng chứng phiên bản phát hành/chuyển giao theo quy trình được duyệt | Kiểm tra metadata ở `T0 + 1 ngày làm việc`, không hứa ngày có kết quả |
| `TASK-SIM-REFUND` | `CHG-SIM-03` | Kế toán hoàn tiền | Điều chỉnh được phê duyệt; giao dịch hoàn thành công và đối chiếu | `T0 + 1 ngày làm việc` |
| `TASK-SIM-BAL` | Khoản phải thu bảo hiểm | Kế toán công nợ | Nhận việc; bằng chứng phân bổ tiền hoặc điều chỉnh có phê duyệt | Đối chiếu ở `T0 + 2 ngày làm việc` |
| `TASK-SIM-ID` | `REC-SIM-A/B` | Quản trị định danh | Biên bản xác minh, quyết định gộp hoặc không gộp và lịch sử liên kết | Kiểm tra tiến độ ở `T0 + 1 ngày làm việc` |
| `TASK-SIM-APT` | Hai lịch hẹn nghi lặp | Điều phối lịch | Xác minh trùng, căn cứ xử lý và dấu vết một yêu cầu không bị thực hiện hai lần | Kiểm tra tiến độ ở `T0 + 1 ngày làm việc` |

Một tác vụ có thể vẫn mở sau khi bản kê bàn giao được lưu. Nếu chưa ai nhận, bản kê hiển thị “chờ xác nhận nhận việc” và chỉ rõ đầu mối đang chịu trách nhiệm phân công lại.

### 8.3. Đối chiếu ngay sau điều chỉnh giảm, trước khi hoàn tiền

Sau khi ghi điều chỉnh `ADJ-SIM-03 = -500.000` liên kết `CHG-SIM-03`:

```text
Phí ròng = 5.000.000 - 500.000 = 4.500.000
Người bệnh chịu ròng = 2.300.000 - 500.000 = 1.800.000
Bảo hiểm giả lập chịu = 2.700.000

Tiền thực nhận = 2.300.000 + 1.000.000 = 3.300.000
Tiền hoàn thực chi tại thời điểm này = 0
Khoản cần hoàn người bệnh = 500.000
Khoản phải thu bảo hiểm = 2.700.000 - 1.000.000 = 1.700.000

Kiểm tra tại thời điểm này:
3.300.000 + 1.700.000 - 500.000 = 4.500.000
```

Trong đồng nhất thức cuối, `500.000` là nghĩa vụ phải hoàn chưa chi. Không gọi `3.300.000` là số tiền sau hoàn. Nếu giao dịch hoàn bị lỗi, giữ đúng ảnh trạng thái này và mở việc khắc phục, không ghi chi thành công.

### 8.4. Đối chiếu sau khi hoàn tiền thành công

Giả sử ở sự kiện tiếp theo có `REF-SIM-03 = 500.000` thành công và đã được kế toán đối chiếu. Không có khoản thu hoặc điều chỉnh mới nào khác.

| Chỉ tiêu | Người bệnh | Bảo hiểm giả lập | Tổng |
|---|---:|---:|---:|
| Phần trách nhiệm sau hủy | 1.800.000 | 2.700.000 | 4.500.000 |
| Đã thu | 2.300.000 | 1.000.000 | 3.300.000 |
| Đã hoàn | 500.000 | 0 | 500.000 |
| Thu ròng đã phân bổ | 1.800.000 | 1.000.000 | 2.800.000 |
| Còn phải thu | 0 | 1.700.000 | 1.700.000 |
| Còn phải hoàn | 0 | 0 | 0 |

```text
4.500.000 = 1.800.000 + 2.700.000
4.500.000 = 2.800.000 + 1.700.000
```

Khoản phải thu bảo hiểm còn lại gồm `200.000` ở dòng 01, `900.000` ở dòng 02 và `600.000` ở dòng 04. Tổng là `1.700.000`; dòng 03 sau hủy không còn phần phải thu. Những khoản này tiếp tục nằm trong hàng đợi kế toán, không làm thay đổi sự kiện chuyên môn hoặc sự kiện hiện diện của người bệnh.

### 8.5. Bản bàn giao phải nói rõ điều còn mở

Các bản kê đều liên kết cùng lượt và có người lập, thời điểm chụp, nguồn dữ liệu, phiên bản trước và phạm vi người được nhận. Bản kê không phải nội dung của tài liệu thành phần `DOC-SIM-09`.

| Bản kê | Mốc chụp | Phí đã ghi nhận ròng | Tiền thực giữ | Phải hoàn còn lại | Phải thu bảo hiểm |
|---|---|---:|---:|---:|---:|
| `PACK-SIM-01/v1` | `T0`, chưa ghi điều chỉnh | 5.000.000 | 3.300.000 | Đề nghị 500.000 đang chờ căn cứ điều chỉnh được ghi sổ | 1.700.000 |
| `PACK-SIM-01/v2` | `T1`, đã ghi `ADJ-SIM-03` | 4.500.000 | 3.300.000 | 500.000 | 1.700.000 |
| `PACK-SIM-01/v3` | `T2`, đã đối chiếu `REF-SIM-03` | 4.500.000 | 2.800.000 | 0 | 1.700.000 |

Tóm tắt tại `T1` có thể ghi:

> Bản kê `PACK-SIM-01/v2` của lượt `IP-SIM-2509` lưu ảnh trạng thái tại `T1`. `DOC-SIM-09/v1` còn chờ phê duyệt; `RES-SIM-02` chưa có bản phát hành theo nguồn. Phí ròng sau điều chỉnh là 4.500.000 đồng giả lập. Người bệnh chịu 1.800.000 đồng và đã nộp 2.300.000 đồng; 500.000 đồng còn phải hoàn, chưa chi. Bảo hiểm giả lập chịu 2.700.000 đồng, đã thu 1.000.000 đồng, còn phải thu 1.700.000 đồng. Việc còn mở được theo dõi tại sổ tồn đọng với các đầu mối tương ứng.

Tại `T2`, sinh `v3` liên kết `v2`, cập nhật hoàn thành công 500.000 đồng, tiền thực giữ 2.800.000 đồng và phải hoàn còn lại bằng 0. Không có sự kiện mới về tài liệu, kết quả, định danh hay lịch hẹn thì giữ nguyên trạng thái các nhánh đó. Không cập nhật ngược `v1` hoặc `v2` để chúng có vẻ đã biết giao dịch xảy ra sau đó.

### 8.6. Các nhánh ngoại lệ cần giữ được

1. **Kết quả `v1` đã gửi rồi nguồn phát hành `v2`:** giữ `v1`, liên kết thay thế, xác định các nơi đã nhận `v1` và giao đầu mối có thẩm quyền xử lý bản mới. Không sao chép nội dung kết quả vào phiếu thu.
2. **Yêu cầu hoàn tiền bị gửi lại hai lần:** cùng khóa nghiệp vụ chỉ cho ra một khoản hoàn; lần lặp liên kết giao dịch cũ. Nếu trạng thái thực thi không rõ, đối chiếu trước khi thử lại.
3. **Đầu mối tài liệu nghỉ hoặc từ chối:** việc vẫn thuộc đầu mối phân công hiện tại cho đến khi người nhận thay xác nhận. Lưu lý do và thời điểm chuyển.
4. **Phát hiện nghi trùng hồ sơ sau bàn giao:** mở việc xác minh, không xóa tài liệu cũ hoặc chuyển công nợ sang hồ sơ khác khi chưa phê duyệt. Nếu được gộp, giữ khả năng truy từ mã trên bản đã phát hành tới định danh đã được xác nhận.
5. **Bảo hiểm gửi thông tin khác với căn cứ phân bổ:** đưa chênh lệch vào hàng đợi đối chiếu, lưu phiên bản và người xử lý. Không tự ghi khoản này thành nợ của người bệnh.
6. **Một hệ thống nguồn tạm gián đoạn:** bản kê ghi thời điểm cập nhật cuối và đối tượng chưa kiểm chứng. Không suy ra “không còn kết quả” từ một danh sách truy vấn rỗng khi nguồn lỗi.

### 8.7. Đầu ra hoàn chỉnh và điểm chọn thiết kế

Điểm kết thúc của ví dụ là **đã ghi bản kê `v3` và đã xác nhận trách nhiệm tiếp tục xử lý**, không phải mọi hồ sơ, kết quả, công nợ đều đã xong. Giả sử các đầu mối chính trong mục 8.2 đã xác nhận nhận việc bằng các mã `ACK-SIM-DOC`, `ACK-SIM-RES`, `ACK-SIM-REFUND`, `ACK-SIM-BAL`, `ACK-SIM-ID` và `ACK-SIM-APT`, mỗi xác nhận lưu vai trò và thời điểm. Sổ đầu ra tại `T2` là:

| Tác vụ | Trạng thái đầu ra | Bằng chứng hiện có và việc tiếp theo |
|---|---|---|
| `TASK-SIM-DOC` | Chờ nguồn | `ACK-SIM-DOC`; vẫn theo dõi bản được phê duyệt thay cho `DOC-SIM-09/v1` |
| `TASK-SIM-RES` | Chờ nguồn | `ACK-SIM-RES`; theo dõi metadata phát hành, không nhập nội dung kết quả |
| `TASK-SIM-REFUND` | Đã hoàn tất | `ACK-SIM-REFUND`, `ADJ-SIM-03`, `REF-SIM-03` thành công và bản đối chiếu `REC-SIM-FIN-03` |
| `TASK-SIM-BAL` | Đang xử lý | `ACK-SIM-BAL`; tiếp tục đối chiếu khoản bảo hiểm 1.700.000 theo ba dòng phí còn lại |
| `TASK-SIM-ID` | Đang xử lý | `ACK-SIM-ID`; chờ kết luận xác minh và phê duyệt, chưa gộp `REC-SIM-A/B` |
| `TASK-SIM-APT` | Đang xử lý | `ACK-SIM-APT`; kiểm tra hai lịch cùng yêu cầu, chưa xóa hoặc phát sinh lượt mới |

Gói đầu ra gồm bản kê `v3`, liên kết không ghi đè tới `v1/v2`, sổ sáu tác vụ trên, sổ tiền mục 8.4, tham chiếu nguồn `EXT-SIM-09/v1` chỉ ở dạng mã/phiên bản và nhật ký tạo/xem/bàn giao. Các đầu mối được cấp quyền chỉ nhận phần việc và metadata thuộc phạm vi của họ, không nhận toàn bộ hồ sơ theo mặc định. Bằng chứng nhận tác vụ không đồng nghĩa với đã gửi tài liệu cho người bệnh hoặc đã trả kết quả.

**Ba điểm phân tích thiết kế:**

1. **Chụp theo sự kiện thay vì sửa một bản tổng:** `v1/v2/v3` giải thích được tại sao tiền thực giữ đổi mà khoản phải thu bảo hiểm không đổi; người kiểm tra không phải đoán dữ liệu nào đến sau.
2. **Đóng tác vụ theo bằng chứng riêng:** có thể đóng việc hoàn tiền mà giữ năm việc khác mở. Cách này tránh mất việc chỉ vì một nhánh hoặc lượt ở hệ thống nguồn đã đổi trạng thái.
3. **Tách quyền và phần trách nhiệm:** mã xác nhận gắn đúng đầu mối; phần bảo hiểm vẫn nằm ở đúng bên chịu. Điều này tránh lộ nội dung kết quả cho thu ngân và tránh biến thiếu tiền bảo hiểm thành nợ của người bệnh.

Bộ tiêu chí chấp nhận cho sản phẩm hành chính:

| Mã | Given — Đã có | When — Khi | Then — Kết quả kiểm chứng |
|---|---|---|---|
| `AC-SIM-01` | `v1` tại `T0`, đã thu 3.300.000 | Ghi điều chỉnh giảm 500.000 được phê duyệt | Sinh `v2`; phí ròng 4.500.000, thực giữ vẫn 3.300.000, phải hoàn 500.000; `v1` không đổi |
| `AC-SIM-02` | `v2`, hoàn chưa chi | Nhận `REF-SIM-03` thành công và bằng chứng đối chiếu | Sinh `v3`; thực giữ 2.800.000, phải hoàn 0, phải thu bảo hiểm 1.700.000; chỉ việc hoàn tiền đủ bằng chứng được đóng |
| `AC-SIM-03` | `REF-SIM-03` đã ghi, cùng khóa nghiệp vụ hủy dòng 03 | Thông điệp hoàn cũ được phát lại | Trả tham chiếu giao dịch đã có; không tạo hoàn thứ hai, không làm tiền thực giữ giảm tiếp |
| `AC-SIM-04` | Tác vụ kết quả chưa có xác nhận người nhận thay | Đầu mối được đề xuất nhận từ chối | Lưu lý do, đầu mối phân công hiện tại vẫn theo dõi; tác vụ còn mở, không phát sinh hạn chế với người bệnh |

Các nhánh còn lại ở mục 8.6 phải được kiểm thử riêng; không cộng dồn giả định của các nhánh độc lập vào số tiền của ca chính.

## 9. Phân quyền và bằng chứng chia sẻ

| Vai trò | Quyền cần cho bài toán | Ranh giới |
|---|---|---|
| Hành chính nội trú | Lập bản kê, xem metadata cần thiết, tạo và theo dõi việc bàn giao | Không sửa nội dung kết quả hoặc xác lập quyết định chuyên môn |
| Quản lý hồ sơ | Kiểm tra tình trạng tài liệu, quản lý phiên bản và phê duyệt theo phân công | Không tự điều chỉnh tiền thu/hoàn |
| Đầu mối phát hành kết quả có thẩm quyền | Tiếp nhận tác vụ, quản lý phát hành/chuyển giao theo quy trình riêng | Quyền chuyên môn và diễn giải không được trao cho BA hoặc nhân viên tài chính |
| Thu ngân/kế toán | Xem căn cứ tài chính tối thiểu, thu/hoàn trong quyền hạn, đối chiếu công nợ | Không cần toàn bộ nội dung kết quả; không giữ giấy tờ làm điều kiện thu nợ |
| Nhân sự xử lý bảo hiểm | Truy cập bộ chứng từ tối thiểu được phép phục vụ đúng yêu cầu đối chiếu | Không xuất toàn bộ hồ sơ chỉ vì cùng một lượt nội trú |
| Quản trị định danh | Xử lý hồ sơ nghi trùng theo xác minh/phê duyệt | Không gộp tự động và không xóa dấu vết tài chính |
| Người bệnh/người đại diện hợp lệ | Nhận thông tin thuộc phạm vi quyền của mình qua kênh được phép | Không coi người trả tiền mặc nhiên có quyền xem mọi tài liệu |
| Người kiểm toán được phân quyền | Xem dấu vết cần thiết cho mục đích kiểm tra đã được cho phép | Không mặc nhiên được sửa hồ sơ nguồn |

Quyền xem phải được kiểm tra cả ở màn hình, API và đường tải tệp. Không chỉ ẩn nút rồi để liên kết cũ vẫn truy cập được. Trước mỗi lần phát hành lại, kiểm tra danh tính người nhận, quyền đại diện và phạm vi chia sẻ tại thời điểm đó; không chỉ dựa vào lần cho phép trước.

Nhật ký cần ghi ít nhất ai, mục đích, đối tượng và phiên bản nào, thời điểm, thao tác, kết quả và mã liên kết. Không ghi mật khẩu, mã xác thực, toàn bộ nội dung kết quả hoặc dữ liệu riêng tư không cần thiết vào log. Bài học chỉ dùng dữ liệu giả lập và không yêu cầu liên hệ hoặc gửi tài liệu cho bất kỳ ai thật.

## 10. Các quy tắc nghiệm thu nghiệp vụ cần chốt

Các quy tắc sau kiểm thử phần mềm hành chính và sổ giả lập, không đánh giá chuyên môn:

- **Đúng lượt, đúng đối tượng:** mọi dòng bản kê truy được về `IP-SIM-2509`; lịch hẹn nghi lặp không tự tạo thêm lượt hay chỉ định.
- **Không có rào cản tài chính:** tài khoản còn phải thu không sinh thao tác ngăn rời cơ sở, giữ giấy tờ hoặc thay đổi chăm sóc; tài chính không có quyền phát sinh quyết định chuyên môn.
- **Không đóng việc theo lượt:** khi hệ thống nguồn ghi nhận sự kiện kết thúc lượt, `TASK-SIM-RES` hoặc `TASK-SIM-BAL` vẫn còn mở nếu chưa có bằng chứng hoàn tất tương ứng.
- **Không có việc vô chủ:** danh sách “chờ nhận” có đầu mối đang chịu trách nhiệm theo dõi và cơ chế chuyển cấp hành chính; không coi gửi thông báo là đã có người nhận.
- **Đúng phiên bản:** tại `T0` thấy trạng thái đang chờ; bản bổ sung về sau không ghi đè lịch sử; truy được ai đã nhận bản cũ.
- **Hủy khác hoàn:** giảm phí 500.000 không tự sinh bằng chứng chi tiền; chỉ giao dịch hoàn thành công mới làm giảm tiền thực giữ.
- **Không lặp nghiệp vụ tiền:** phát lại cùng thông điệp không làm tăng số điều chỉnh hoặc khoản hoàn.
- **Đúng phần từng bên:** sau hoàn thành công, người bệnh chịu ròng 1.800.000, bảo hiểm giả lập chịu 2.700.000, thu ròng 2.800.000 và còn phải thu bảo hiểm 1.700.000.
- **Đúng quyền:** thu ngân không đọc được nội dung kết quả ngoài phạm vi; người nộp tiền không tự có quyền nhận toàn bộ hồ sơ.
- **Đúng giới hạn:** không có quy tắc suy luận ra viện hoặc chăm sóc từ số dư, độ đầy đủ hồ sơ, thời hạn tác vụ hay nội dung kết quả.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả vận hành | Cách sửa trong phạm vi bài |
|---|---|---|
| Một cờ `done` cho lượt, hồ sơ và công nợ | Không biết nhánh nào thật sự còn việc | Dùng trạng thái riêng và bản kê tổng hợp có thời điểm |
| “Còn nợ → khóa toàn bộ giấy tờ” | Biến công nợ thành rào cản với người bệnh | Bỏ điều kiện thu nợ khỏi việc cấp quyền hợp lệ; theo dõi nợ riêng |
| Có lịch hẹn trùng thì xóa lượt nội trú | Mất liên kết chỉ định, kết quả và tiền | Xử lý vòng đời lịch hẹn riêng; không xóa lượt để sửa lịch |
| Gộp hồ sơ theo tên giống nhau | Có thể gửi nhầm tài liệu và chuyển sai khoản nợ | Xác minh/phê duyệt thủ công, lưu mã nguồn và lịch sử |
| Gửi bản nháp như bản hoàn chỉnh | Người nhận không biết tình trạng thật | Gắn nhãn bản nháp, tách luồng phê duyệt và phát hành |
| Sửa trực tiếp bản đã phát hành | Mất khả năng chứng minh đã gửi gì | Sinh phiên bản mới và quan hệ thay thế/bổ sung |
| Giảm phí đồng thời ghi tiền đã hoàn | Sổ đẹp nhưng quỹ chưa thực chi | Tách điều chỉnh, nghĩa vụ hoàn và giao dịch chi |
| Bảo hiểm chưa trả thì ghi người bệnh nợ | Sai phần trách nhiệm của từng bên | Giữ sổ phải thu theo đúng bên và căn cứ phân bổ |
| Quá hạn tự đóng tác vụ | Tồn đọng biến mất khỏi báo cáo | Nhắc đúng đầu mối và chuyển cấp hành chính, không tự hoàn tất |
| Chọn toàn bộ hồ sơ đính kèm để “đỡ thiếu” | Chia sẻ vượt nhu cầu hoặc quyền | Kiểm tra bộ tài liệu tối thiểu và quyền từng người nhận |

## Bài thực hành

Bốn bài độc lập dùng dữ kiện giả lập ghi trong từng đề, không cần nội dung kết quả, dữ liệu thật hoặc liên hệ/giao dịch thật. Các mốc kiểm tra chỉ phục vụ công việc hành chính.

### Bài A. Vẽ ranh giới trạng thái

**Đầu vào:** lượt `IP-SIM-2509` có tham chiếu nguồn `EXT-SIM-09/v1` chỉ chứa mã/phiên bản; tài liệu `DOC-SIM-09/v1` chờ phê duyệt; kết quả `RES-SIM-02` chưa phát hành; khoản phải thu bảo hiểm đã xác nhận 1.700.000 đồng. Không có thông tin chuyên môn trong đề.

**Đầu ra:** lập bảng bốn dòng cho tham chiếu nguồn ngoài phạm vi, gói giấy tờ, kết quả và công nợ. Mỗi dòng có nguồn cập nhật, vai trò được xử lý và một điều không được suy ra. Thêm một quy tắc kiểm thử chứng minh thay đổi công nợ không phát sinh hay sửa sự kiện hiện diện hoặc quyết định chuyên môn.

### Bài B. Kiểm tra sổ hoàn tiền

**Đầu vào:** phí gốc 5.000.000 đồng, người bệnh chịu 2.300.000 và đã nộp đủ; bảo hiểm giả lập chịu 2.700.000, đã chuyển 1.000.000. Dịch vụ 500.000 hoàn toàn thuộc phần người bệnh có căn cứ hủy; điều chỉnh giảm đã ghi, chưa có khoản thu khác. Xét riêng ảnh sau điều chỉnh chưa chi hoàn và ảnh sau hoàn thành công 500.000 đã đối chiếu.

**Đầu ra:** lập bảng hai thời điểm gồm phí ròng, phần người bệnh chịu, tiền thực giữ, còn phải hoàn và còn phải thu theo bên; viết đồng nhất thức đối chiếu cho mỗi ảnh. Nêu bằng chứng còn thiếu nếu giao diện báo “đã hoàn” nhưng chỉ có phiếu đề nghị.

### Bài C. Bàn giao không mất việc

**Đầu vào:** `TASK-SIM-RES` theo dõi metadata của `RES-SIM-02` thuộc `IP-SIM-2509`; nguồn chưa phát hành. Đầu mối hành chính `ROLE-SIM-COORD` đang phụ trách phân công. Người nhận đề xuất `ROLE-SIM-RESULT-A` chưa xác nhận, sau đó vắng mặt; có thể đề xuất `ROLE-SIM-RESULT-B`. Hạn kiểm tra hành chính giả lập là `T0 + 1 ngày làm việc`.

**Đầu ra:** soạn một dòng tác vụ trước chuyển và nhật ký hai sự kiện đề xuất/nhận thay, nêu chủ sở hữu trong khoảng chưa có xác nhận. Chỉ rõ bằng chứng nhận việc khác bằng chứng hoàn tất việc chuyển giao kết quả như thế nào.

### Bài D. Bản thay thế và hồ sơ nghi trùng

**Đầu vào:** `RES-SIM-02/v1` của `ORD-SIM-02`, lượt `IP-SIM-2509`, hồ sơ `REC-SIM-A` đã được nguồn phát hành và chuyển qua `SEND-SIM-01` tới người nhận giả lập được phép tại lần gửi đó. Nguồn tiếp tục phát hành `v2` thay `v1`, chỉ có metadata. `REC-SIM-B` vẫn chỉ nghi trùng, chưa có phê duyệt gộp. Cùng lúc, hai lịch `APT-SIM-01/02` cùng tham chiếu một yêu cầu lịch; chưa có kết luận xử lý trùng lịch.

**Đầu ra:** lập bảng liên kết/nhật ký cần giữ cho ba nhánh kết quả, định danh và lịch hẹn; chỉ định vai trò xử lý mỗi nhánh. Viết ba tiêu chí chấp nhận kiểm tra giữ phiên bản cũ, không gộp chưa phê duyệt và không xóa lượt để sửa lịch; không diễn giải nội dung kết quả hoặc đưa ra thời điểm chăm sóc.

<details>
<summary>Đáp án gợi ý bài thực hành A–D</summary>

**Bài A:** Bảng phân tách tối thiểu như sau:

| Lớp | Nguồn cập nhật và vai trò | Không được suy ra |
|---|---|---|
| Tham chiếu ngoài phạm vi | Hệ thống nguồn có thẩm quyền; hành chính chỉ tiếp nhận mã/phiên bản | BA tự quyết định việc ra viện |
| Gói giấy tờ | Nguồn tài liệu và người được giao phê duyệt; hành chính cập nhật bản kê theo metadata | Có bản kê nghĩa là mọi tài liệu đã hoàn chỉnh |
| Kết quả | Nguồn phát hành, đầu mối được ủy quyền theo dõi/chuyển giao | Chưa phát hành nghĩa là có thể tự hủy dịch vụ |
| Công nợ | Kế toán nhận căn cứ phân bổ và chứng từ thu/hoàn | Còn nợ nghĩa là được giữ người hoặc giấy tờ |

Quy tắc kiểm thử: khi cập nhật khoản bảo hiểm từ 1.700.000 xuống số dư mới có chứng từ, chỉ sổ tài chính và tác vụ liên quan đổi; mã/phiên bản sự kiện hiện diện, nguồn chuyên môn không đổi. Mỗi lớp có nguồn và thẩm quyền riêng nên không được cập nhật chéo chỉ vì tiện đóng sổ.

**Bài B:**

| Ảnh | Phí ròng | Người bệnh chịu | Tiền thực giữ | Phải hoàn người bệnh | Phải thu người bệnh | Phải thu bảo hiểm |
|---|---:|---:|---:|---:|---:|---:|
| Sau điều chỉnh, chưa hoàn | 4.500.000 | 1.800.000 | 3.300.000 | 500.000 | 0 | 1.700.000 |
| Sau hoàn thành công | 4.500.000 | 1.800.000 | 2.800.000 | 0 | 0 | 1.700.000 |

Ảnh thứ nhất: 3.300.000 + 1.700.000 − 500.000 = 4.500.000. Ảnh thứ hai: 2.800.000 + 1.700.000 = 4.500.000. Trách nhiệm bảo hiểm vẫn 2.700.000 vì dòng hủy chỉ thuộc phần người bệnh. Thiếu giao dịch chi thành công liên kết khoản thu/dòng hủy và bằng chứng đối chiếu thì chưa thể ghi “đã hoàn”; phiếu đề nghị chỉ mô tả việc cần thực hiện.

**Bài C:** Dòng trước chuyển có `TASK-SIM-RES | IP-SIM-2509 | RES-SIM-02 | chưa phát hành | chờ nhận | đầu mối phân công ROLE-SIM-COORD | nhận đề xuất ROLE-SIM-RESULT-A | kiểm tra T0 + 1 ngày làm việc`. Không chép nội dung kết quả vào dòng này.

| Sự kiện | Dấu vết và trách nhiệm |
|---|---|
| Đề xuất B thay A do A vắng | Lưu người đề xuất, thời điểm, lý do, vai trò cũ/mới và trạng thái chờ xác nhận; `ROLE-SIM-COORD` vẫn theo dõi |
| B chấp nhận nhận việc | Lưu xác nhận của `ROLE-SIM-RESULT-B`, thời điểm và liên kết sự kiện đề xuất; B tiếp nhận trách nhiệm tác vụ, bên phân công giữ lịch sử |

Xác nhận của B chỉ chứng minh việc theo dõi đã có người nhận, chưa chứng minh kết quả đã được phát hành/chuyển giao. Tác vụ còn mở cho tới khi có bộ bằng chứng phù hợp của nhánh kết quả theo quy trình được duyệt; nguồn chưa phát hành thì ghi chờ nguồn, không tự hoàn tất.

**Bài D:**

| Nhánh | Liên kết/nhật ký phải giữ | Vai trò xử lý |
|---|---|---|
| Kết quả | `ORD-SIM-02 → RES-SIM-02/v1,v2`, cùng lượt/hồ sơ gốc; nguồn phát hành, quan hệ `v2` thay `v1`, lý do do nguồn cung cấp, `SEND-SIM-01` và người từng nhận `v1` | Đầu mối phát hành có thẩm quyền; kiểm tra lại danh tính/quyền/phạm vi trước lần gửi mới |
| Định danh | `REC-SIM-A/B` ở trạng thái nghi trùng; yêu cầu xác minh, người phụ trách, kết luận và phê duyệt khi có | Quản trị định danh theo phân công; chưa được gộp hay chuyển công nợ |
| Lịch hẹn | Hai mã lịch, mã yêu cầu chung, kết quả kiểm tra và lý do cập nhật khi được phê duyệt | Điều phối lịch; không đổi mã lượt hoặc liên kết chỉ định để làm sạch lịch |

Ba tiêu chí: (1) Khi nhận metadata `v2`, vẫn truy được `v1` và lần gửi cũ, không ghi đè tệp cũ, vì phải chứng minh đã phát hành gì. (2) Khi chỉ có cờ nghi trùng chưa phê duyệt, hồ sơ và liên kết tiền giữ nguyên, vì nghi ngờ chưa phải kết luận cùng người. (3) Khi xác định yêu cầu lịch gửi lặp, xử lý ở lớp lịch theo quy trình được duyệt, không xóa `IP-SIM-2509` hay dữ liệu liên quan, vì lịch hẹn không đồng nhất với lượt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bản kê có thể được ghi nhận trong khi một số tác vụ vẫn đang chờ nguồn?
2. “Đã phân công”, “đã nhận tác vụ” và “đã hoàn tất” khác nhau ở bằng chứng nào?
3. Vì sao cần lưu cả thời điểm sự kiện nguồn và thời điểm hệ thống nhận sự kiện?
4. Phần trách nhiệm của bảo hiểm đã được xác nhận nhưng tiền chưa chuyển đủ có tự trở thành khoản phải thu người bệnh không? Vì sao?
5. Người đã thanh toán thay có mặc nhiên được nhận mọi tài liệu hoặc phiên bản kết quả không?
6. Dấu vết nguồn gốc phiên bản và nhật ký truy cập trả lời hai câu hỏi khác nhau nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Bản kê là ảnh chụp những gì đã biết, không phải cam kết mọi nhánh đã hoàn tất. Việc mở có đầu mối và mốc kiểm tra riêng để còn được theo dõi sau bàn giao.
2. Phân công có sự kiện giao việc; nhận tác vụ cần xác nhận từ đúng người/nhóm nhận; hoàn tất cần đầu ra và bằng chứng đúng nhánh. Một thông báo gửi thành công không thay được hai loại bằng chứng sau.
3. Sự kiện có thể đến muộn; hai mốc phân biệt lúc điều xảy ra với lúc hệ thống biết. Nhờ đó không ghi cập nhật mới vào ảnh quá khứ hoặc suy nhầm thứ tự.
4. Không. Phần trách nhiệm và tiền thực nhận là hai lớp khác nhau; chênh lệch cần đối chiếu đúng bên chịu theo căn cứ có thẩm quyền, không tự chuyển sang người bệnh.
5. Không. Vai trò trả tiền không tự tạo quyền xem; phải kiểm tra danh tính, quyền đại diện và phạm vi chia sẻ tại lần gửi hiện tại để tránh chia sẻ vượt quyền.
6. Dấu vết nguồn gốc trả lời phiên bản do ai/nguồn nào tạo hoặc sửa, dựa trên gì; nhật ký truy cập trả lời ai đã xem, tải, gửi hoặc thao tác đối tượng nào và kết quả ra sao. Cần cả hai để truy được lịch sử dữ liệu lẫn việc sử dụng nó.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra mọi dòng bản kê có mã lượt, mã đối tượng, phiên bản hoặc trạng thái chưa có phiên bản và nguồn tương ứng.
- [ ] Đối chiếu các ảnh `T0/T1/T2`; giao dịch sau không xuất hiện như dữ kiện đã biết trong bản kê trước.
- [ ] Kiểm thử ba nhánh giấy tờ, kết quả và tài chính đổi trạng thái độc lập; không có một cờ đóng tất cả.
- [ ] Mỗi việc mở có đầu mối chính, trạng thái nhận việc, hạn kiểm tra hành chính và bằng chứng cần để hoàn tất.
- [ ] Thử người nhận từ chối/vắng mặt; việc còn đầu mối theo dõi và chỉ chuyển trách nhiệm khi người nhận thay xác nhận.
- [ ] Kiểm thử hủy dịch vụ: điều chỉnh giảm không tự ghi chi hoàn; hoàn lỗi hoặc chưa rõ trạng thái vẫn nằm trong hàng đợi đối chiếu.
- [ ] Phát lại cùng yêu cầu điều chỉnh/hoàn; số giao dịch có hiệu lực và số tiền không tăng gấp đôi.
- [ ] Tính lại phần từng bên: phí ròng 4.500.000 bằng 1.800.000 + 2.700.000; sau hoàn bằng thu ròng 2.800.000 + phải thu bảo hiểm 1.700.000.
- [ ] Thử bản kết quả thay thế và hồ sơ nghi trùng; giữ phiên bản/lần gửi cũ, không tự gộp hoặc chuyển khoản nợ khi chưa phê duyệt.
- [ ] Thử truy cập qua màn hình, API và liên kết tải cũ; người trả tiền hoặc thu ngân không đọc tài liệu vượt quyền.
- [ ] Kiểm tra mọi trạng thái công nợ/hồ sơ/tác vụ không sinh thao tác giữ người, giữ giấy tờ, ngừng chăm sóc hoặc suy ra quyết định hay thời điểm ra viện.
- [ ] Kiểm tra nhật ký có người thao tác, lý do, thời điểm, đối tượng/phiên bản và kết quả, không chứa thông tin thật hoặc nội dung chuyên môn không cần thiết.

## Tổng kết

Chuẩn bị hành chính khi còn hồ sơ, kết quả hoặc công nợ là bài toán duy trì trách nhiệm và dấu vết qua nhiều vòng đời. Bản kê phải trung thực theo thời điểm, mỗi việc còn mở có đầu mối và bằng chứng, mỗi khoản tiền có đúng bên chịu, mỗi tài liệu có đúng phiên bản và người nhận hợp lệ. Không dùng các trạng thái này để quyết định việc ra viện, giữ người bệnh hoặc can thiệp vào chăm sóc.

## Tài liệu tham khảo

Các tài liệu dưới đây đã được mở để đối chiếu khái niệm. Bài sử dụng nhất quán FHIR R4 cho các tham khảo; các mã `SIM`, trạng thái tác vụ tiếng Việt, hạn hành chính và sổ tiền đều là mô hình học tập riêng, không phải yêu cầu bắt buộc của FHIR hoặc quy định bảo hiểm tại Việt Nam.

1. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html) — tham khảo biểu diễn công việc và theo dõi tiến trình.
2. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html) — tham khảo chỉ mục tài liệu và quan hệ phiên bản.
3. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) — tham khảo dấu vết tạo/sửa của phiên bản dữ liệu.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) — tham khảo dấu vết truy cập và thao tác phục vụ kiểm tra.
5. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html) — tham khảo tài khoản và liên kết trách nhiệm tài chính, không thay thế sổ thanh toán chi tiết.
