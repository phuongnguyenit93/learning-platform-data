# Dòng chứng từ từ phiếu chỉ định đến đề nghị bảo hiểm thanh toán

> **Trọng tâm bài học:** Truy vết từng dòng dịch vụ từ chỉ định, thực hiện và kết quả đến khoản phí, phần tiền từng bên chịu và hồ sơ đề nghị bảo hiểm. **Nguyên tắc cốt lõi:** Trạng thái nghiệp vụ, phiên bản chứng từ và dòng tiền phải tách biệt; mọi điều chỉnh phải giữ được nguồn gốc thay vì sửa mất lịch sử để làm khớp tổng tiền.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả, khoản phí và giao dịch tiền trong cùng chuỗi vận hành.
- Thiết kế liên kết mức dòng để truy ngược một khoản đề nghị bảo hiểm đến chỉ định, bằng chứng thực hiện và phiên bản kết quả.
- Tính phần người bệnh, bảo hiểm và khoản phải hoàn theo bộ quy tắc giả lập, không nhầm số đề nghị với số đã nhận.
- Kiểm chứng đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả bằng kết quả quan sát được.
- Xác định quyền lập, duyệt, thu/hoàn, gửi hồ sơ và các hành động cần bị chặn theo phạm vi công việc.
- Lập bộ tiêu chí chấp nhận cho phiên bản hồ sơ đã chốt, chống gửi lặp và đối chiếu chênh lệch sau phản hồi bảo hiểm.

## Phạm vi của dòng chứng từ

Một dịch vụ có tên trong phiếu chỉ định chưa đồng nghĩa với dịch vụ đã được thực hiện, đã có kết quả, đã thu tiền hoặc đã được bảo hiểm chấp nhận thanh toán. Bài học này phân tích cách các chứng từ vận hành liên kết với nhau để cơ sở y tế trả lời bốn câu hỏi độc lập:

- Ai được phục vụ, trong lượt khám nào, theo yêu cầu nào?
- Dịch vụ hoặc việc cấp phát thực tế đã diễn ra đến đâu, ai xác nhận?
- Khoản phải thu phát sinh, bị hủy hoặc được hoàn là bao nhiêu?
- Bên nào dự kiến chịu tiền, bên nào đã chấp nhận và bên nào đã trả?

Đây là nội dung phân tích nghiệp vụ cho `BUSINESS_DOMAIN_HEALTHCARE`, thuộc bản đồ vận hành cơ sở y tế. Trọng tâm là quan hệ giữa tiếp nhận, thực hiện dịch vụ, trả kết quả, cấp phát thuốc, viện phí và đối chiếu bảo hiểm. Bài không hướng dẫn chẩn đoán, lựa chọn dịch vụ hay điều trị. Mọi mức giá, tỷ lệ, điều kiện bảo hiểm, tên dịch vụ và mã chứng từ dưới đây đều là **giả lập để thiết kế và kiểm thử hệ thống**. Chúng không mô tả quyền lợi của một hợp đồng, chương trình bảo hiểm hoặc biểu mẫu pháp lý có thật.

## Những đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa nghiệp vụ | Khóa minh họa | Không thể dùng thay cho |
|---|---|---|---|
| Hồ sơ người bệnh | Danh tính và thông tin dùng để nhận diện người được phục vụ qua nhiều lần đến | `HS-100` | Một lịch hẹn hoặc một khoản phải thu |
| Lịch hẹn | Dự kiến đến một thời điểm, địa điểm, nhân sự hoặc tài nguyên | `LH-1007` | Bằng chứng người bệnh đã đến hoặc dịch vụ đã thực hiện |
| Lượt khám | Một lần tiếp nhận và tổ chức phục vụ, gắn với người bệnh tại cơ sở | `LK-1007` | Toàn bộ lịch sử của người bệnh |
| Phiếu chỉ định | Yêu cầu nghiệp vụ cho một hoặc nhiều dịch vụ; có người lập, thời điểm và từng dòng | `CD-071` | Kết quả hoặc chứng từ thu tiền |
| Thực hiện dịch vụ | Ghi nhận đơn vị phụ trách đã nhận, bắt đầu và hoàn tất một dòng dịch vụ | `TH-071-02` | Mặc nhiên đã có kết quả được phát hành |
| Kết quả | Nội dung đầu ra của dịch vụ, có phiên bản và trạng thái duyệt/phát hành | `KQ-071-02/v1` | Toàn bộ phiếu chỉ định hoặc quyền lợi bảo hiểm |
| Khoản phí | Nghĩa vụ thanh toán phát sinh theo quy tắc ghi nhận của cơ sở | `P-071-02` | Dòng kết quả hoặc dòng tiền thực thu |
| Chứng từ thu/hoàn | Một giao dịch tiền thực tế đã được xác nhận | `PT-071`, `HT-071` | Tổng giá dịch vụ hoặc số bảo hiểm dự kiến chịu |
| Hồ sơ đề nghị bảo hiểm | Tập thông tin yêu cầu bên bảo hiểm thanh toán các khoản đủ điều kiện gửi | `YC-071/v1` | Quyết định chấp nhận hoặc tiền bảo hiểm đã về |

Quan hệ thường gặp là một hồ sơ có nhiều lịch hẹn và nhiều lượt khám; một lượt khám có nhiều phiếu chỉ định; một phiếu có nhiều dòng. Một dòng có thể phát sinh nhiều lần thực hiện, mẫu hoặc bản kết quả tùy loại dịch vụ. Không mặc định quan hệ một-một giữa chỉ định và kết quả.

Lịch hẹn có thể bị hủy trước tiếp nhận; lượt khám có thể được mở cho người đến trực tiếp không có lịch hẹn. Khi đổi lịch, không được nhân bản lượt khám và khoản phí chỉ vì tạo một lịch hẹn mới. Khi một dòng dịch vụ được chuyển sang đơn vị thực hiện khác, phải chỉ rõ đó là chuyển xử lý dòng cũ hay tạo yêu cầu mới thay thế, tránh ghi nhận hai lần.

## Bản đồ nối chứng từ

```mermaid
flowchart TD
    HS["Hồ sơ người bệnh"] --> LH["Lịch hẹn nếu có"]
    HS --> LK["Lượt khám"]
    LH --> LK
    LK --> CD["Phiếu chỉ định và từng dòng"]
    CD --> TH["Tiếp nhận và thực hiện dịch vụ"]
    TH --> KQ["Kết quả được duyệt và phát hành"]
    CD --> CP["Yêu cầu và xác nhận cấp phát nếu có"]
    CD --> PH["Khoản phí theo chính sách ghi nhận"]
    CP --> PH
    PH --> PC["Phân bổ trách nhiệm thanh toán"]
    PC --> TN["Thu tiền người bệnh và hoàn nếu có"]
    PH --> CT["Đối chiếu thực hiện với phí"]
    TH --> CT
    KQ --> CT
    CP --> CT
    CT --> YC["Đề nghị bảo hiểm phiên bản đã chốt"]
    YC --> PHANHOI["Tiếp nhận, chấp nhận hoặc yêu cầu bổ sung"]
    PHANHOI --> TT["Đối chiếu và ghi nhận tiền bảo hiểm"]
```

Sơ đồ không khẳng định mọi cơ sở đều thu sau thực hiện. Cơ sở có thể thu trước, thu sau hoặc nhận tạm ứng. Điều cần mô tả là quy tắc chuyển trạng thái và liên kết chứng từ, không phải ép toàn bộ vận hành vào một thứ tự thanh toán duy nhất.

Ví dụ: nếu cơ sở thu trước thì khoản phí và phiếu thu có thể xuất hiện khi dịch vụ chưa thực hiện. Khi đó, phiếu thu chỉ chứng minh đã nhận tiền, không được dùng làm bằng chứng hoàn tất dịch vụ để gửi bảo hiểm.

### Khóa truy vết ở mức dòng

Mỗi dòng nên mang tối thiểu các khóa: `patient_id`, `encounter_id`, `order_id`, `order_line_id`, `service_code` và `performing_unit_id`. Các chứng từ phía sau bổ sung khóa của chính mình và tham chiếu về `order_line_id` hoặc một bảng ánh xạ được kiểm soát.

Các khóa phải đủ để đi theo cả hai chiều:

- Từ dòng đề nghị bảo hiểm về khoản phí, lần thực hiện và bằng chứng phù hợp.
- Từ dòng chỉ định đến các lần thực hiện, phiên bản kết quả, phân bổ trách nhiệm, thu/hoàn và đề nghị đã gửi.

Không chỉ nối bằng họ tên, số điện thoại, ngày khám hoặc tổng tiền. Những thuộc tính này có thể trùng, thay đổi hoặc không đủ phân biệt hai dịch vụ trong cùng lượt khám. Nếu chứng từ bảo hiểm gộp nhiều khoản phí thành một dòng, bảng ánh xạ phải chỉ rõ từng khoản nguồn và số tiền đóng góp; tổng tiền nguồn phải bằng tiền dòng gộp.

## Ý nghĩa và điều kiện của từng chặng

### Từ chỉ định đến xác nhận thực hiện

Phiếu chỉ định cần có người lập được phân quyền, thời điểm lập, lượt khám, danh sách dịch vụ, đơn vị thực hiện và tình trạng hiệu lực. Trạng thái nháp chưa tạo lệnh thực hiện chính thức. Khi phát hành, hệ thống khóa các trường có ảnh hưởng đến nhận diện và trách nhiệm; thay đổi sau đó phải đi qua sửa đổi hoặc hủy có lưu vết.

Đơn vị thực hiện ghi nhận đã tiếp nhận, từ chối có lý do, bắt đầu, hoàn tất hoặc dừng. Thời điểm hoàn tất phải do nguồn có thẩm quyền xác nhận. Không suy ra hoàn tất chỉ từ việc đã in phiếu, người bệnh đã thanh toán hay hồ sơ bảo hiểm sắp hết hạn gửi.

Cần phân biệt:

- Hủy trước thực hiện: không còn yêu cầu phục vụ cho dòng đó; xử lý khoản tiền liên quan theo chính sách hủy đã thống nhất.
- Dừng sau khi đã bắt đầu: ghi rõ phần đã thực hiện và bằng chứng; không tự dùng cùng cách hủy toàn bộ như dịch vụ chưa bắt đầu.
- Lập lại dịch vụ: xác định đó là lần thực hiện bổ sung thuộc dòng cũ hay một chỉ định mới. Quy tắc phí tương ứng phải được xác định riêng, không tự động nhân đôi phí.

### Từ thực hiện đến kết quả

Kết quả có thể qua các trạng thái nháp, chờ duyệt, đã duyệt, đã phát hành, bị thay thế bởi phiên bản mới. Không phải mọi dòng phí đều sinh một tài liệu kết quả riêng. Với cấp phát thuốc, bằng chứng thường là xác nhận cấp phát và giao nhận trong mô hình vận hành; với dịch vụ có kết quả, bằng chứng là bản kết quả hợp lệ cùng sự kiện thực hiện.

Mốc được phép trả cho người bệnh và mốc được phép đưa vào bộ hồ sơ bảo hiểm phải được xác định riêng. Ví dụ giả lập trong bài này: kết quả của dịch vụ XN-A phải được duyệt và phát hành trước khi dòng phí được đưa vào đề nghị bảo hiểm. Đây là quy tắc kiểm thử, không phải điều kiện áp dụng cho mọi dịch vụ thực tế.

### Từ dịch vụ đến khoản phí và dòng tiền

Khoản phí trả lời “phải thanh toán bao nhiêu”; phiếu thu trả lời “đã nhận bao nhiêu”. Hai đối tượng không thay thế nhau. Nếu người bệnh nộp tạm ứng chưa phân bổ, phải giữ số dư tạm ứng và các lần phân bổ riêng; không ghi nhận mọi tiền tạm ứng thành doanh thu dịch vụ đã hoàn tất.

Mỗi khoản phí cần lưu số lượng, đơn giá, giảm trừ nếu có, phiên bản giá, thời điểm áp dụng, dòng chỉ định nguồn và trạng thái. Chính sách giá được chụp tại thời điểm tính phí để việc đổi bảng giá sau này không âm thầm thay đổi chứng từ cũ. Nếu tính lại, phải có lý do và một giao dịch điều chỉnh liên kết.

Một lượt khám có thể có nhiều lần thu và hoàn, thanh toán bằng nhiều phương thức. Cần phân biệt số tiền hệ thống dự kiến thu, giao dịch đang chờ xác nhận và tiền đã xác nhận thành công. Lần thử thanh toán thất bại không được tính vào tiền đã thu.

### Từ viện phí đến hồ sơ đề nghị bảo hiểm

Trước khi gửi, người lập hồ sơ đối chiếu danh tính, lượt khám, điều kiện bảo hiểm giả lập, bằng chứng dịch vụ, khoản phí và phiên bản phân bổ trách nhiệm. Bộ đề nghị là ảnh chụp của các dữ liệu đã kiểm tra tại lúc chốt, không phải một màn hình luôn tự đổi theo dữ liệu hiện hành.

Cần tách ít nhất các số tiền sau:

| Số tiền | Câu hỏi được trả lời |
|---|---|
| Tổng phí hợp lệ sau điều chỉnh | Cơ sở còn ghi nhận bao nhiêu tiền dịch vụ? |
| Bảo hiểm dự kiến chịu | Theo quy tắc đang áp dụng, cơ sở tạm phân bổ cho bảo hiểm bao nhiêu? |
| Số đã đề nghị | Phiên bản hồ sơ đã gửi yêu cầu bao nhiêu? |
| Số bảo hiểm đã chấp nhận | Phản hồi có thẩm quyền chấp thuận bao nhiêu? |
| Số bảo hiểm đã thanh toán | Cơ sở đã xác nhận nhận được bao nhiêu tiền? |
| Phần người bệnh chịu | Số tiền có căn cứ phân bổ cho người bệnh, không phải mọi chênh lệch chưa giải thích được |

Đề nghị đã gửi không có nghĩa là đã được chấp nhận. Bảo hiểm chấp nhận cũng không có nghĩa tiền đã về. Phần đang tranh chấp không được tự động chuyển cho người bệnh để làm cho báo cáo “hết công nợ”.

## Sản phẩm mẫu: từ CD-071 đến YC-071/v1

### Tình huống và quy tắc mô phỏng

Ngày nghiệp vụ giả lập là 16/04/2026. Người bệnh có mã `HS-100`, lịch hẹn `LH-1007`, đã được tiếp nhận vào lượt `LK-1007`. Phiếu `CD-071` có bốn dòng dưới đây. Đơn vị tiền là đồng Việt Nam; dấu chấm dùng để phân nhóm hàng nghìn.

Bên bảo hiểm giả lập `BH-MP` được xác minh còn hiệu lực cho lượt này. Quy tắc mô phỏng `QT-BH-01/v1`:

1. Căn cứ tính bảo hiểm của mỗi dòng lấy đúng từ bảng dữ liệu dưới đây, không tự suy ra từ giá dịch vụ.
2. Bảo hiểm dự kiến chịu bằng 80% căn cứ tính của dòng còn hiệu lực. Người bệnh chịu phần giá còn lại, bao gồm cả phần ngoài căn cứ tính.
3. Dòng bị hủy trước thực hiện không đủ điều kiện đề nghị. Thuốc X trong tình huống không thuộc căn cứ tính bảo hiểm.
4. Dòng khám phải có xác nhận hoàn tất; XN-A phải hoàn tất và có kết quả đã duyệt, phát hành. Không cần kèm bản ghi chứa mọi thông tin của toàn bộ hồ sơ người bệnh.
5. Chưa có bên tài trợ khác, miễn giảm hoặc khoản phạt hủy. Khi hủy dòng chưa thực hiện, hoàn toàn bộ phần người bệnh đã nộp riêng cho dòng đó.
6. Mọi số trong ví dụ đều chia hết, nên không phát sinh làm tròn. Nếu triển khai các số khác, phải xác định cách làm tròn ở mức dòng và quy tắc xử lý chênh lệch tổng.

| Dòng | Hạng mục giả lập | Giá phải thu ban đầu | Căn cứ tính bảo hiểm | BH-MP dự kiến chịu | Người bệnh chịu |
|---|---|---:|---:|---:|---:|
| `D01` | Dịch vụ khám ngoại trú | 200.000 | 150.000 | 120.000 | 80.000 |
| `D02` | Xét nghiệm A, mã `XN-A` | 300.000 | 300.000 | 240.000 | 60.000 |
| `D03` | Dịch vụ kỹ thuật B, mã `DV-B` | 400.000 | 350.000 | 280.000 | 120.000 |
| `D04` | Hạng mục thuốc giả lập X | 100.000 | 0 | 0 | 100.000 |
| **Tổng** | | **1.000.000** | **800.000** | **640.000** | **360.000** |

Tên thuốc X chỉ là nhãn hàng hóa giả lập để minh họa chứng từ cấp phát; bài không cung cấp chỉ định sử dụng, liều dùng hay hướng dẫn điều trị.

### Các sự kiện vận hành

| Thứ tự | Sự kiện | Chứng từ/sự kiện cần có | Ảnh hưởng tiền |
|---|---|---|---|
| 1 | Phát hành `CD-071` và tính phí | Bốn dòng chỉ định, bốn khoản phí, phân bổ `PB-071/v1` | BH dự kiến 640.000; người bệnh 360.000 |
| 2 | Thu trước đủ phần người bệnh | `PT-071` thành công, 360.000; phân bổ tới từng dòng | Tiền người bệnh thực thu 360.000, chưa chứng minh dịch vụ hoàn tất |
| 3 | Hoàn tất khám và XN-A, phát hành kết quả A | Xác nhận `D01`, `TH-071-02`, `KQ-071-02/v1` | Giữ phí D01, D02 |
| 4 | Xác nhận cấp phát đủ hạng mục X | `CP-071-04`, số lượng cấp thực tế và người xác nhận nhận | Giữ phí D04; không đưa tiền thuốc vào yêu cầu BH |
| 5 | Hủy D03 khi chưa bắt đầu | `HUY-071-03`, lý do giả lập “không tiếp tục sử dụng dịch vụ”, người duyệt | Giảm phí 400.000; giảm BH dự kiến 280.000; giảm phần người bệnh 120.000 |
| 6 | Hoàn lại phần D03 đã thu | `HT-071` tham chiếu `PT-071` và D03 | Hoàn 120.000; thu ròng người bệnh còn 240.000 |
| 7 | Đối chiếu rồi chốt đề nghị | `PB-071/v2`, `YC-071/v1` | Đề nghị BH 360.000 cho D01 và D02 |
| 8 | BH-MP chấp nhận toàn bộ đề nghị | Phản hồi giả lập `PH-071` | Đã chấp nhận 360.000, chưa mặc định đã nhận tiền |
| 9 | Xác nhận tiền BH-MP về đủ | Giao dịch nhận tiền `TTBH-071`, ánh xạ `YC-071/v1` | Tiền BH đã nhận 360.000 |

Trạng thái cuối của tình huống cơ sở:

- Phí còn hiệu lực: 200.000 + 300.000 + 100.000 = **600.000**.
- BH-MP chịu: 120.000 + 240.000 = **360.000**.
- Người bệnh chịu: 80.000 + 60.000 + 100.000 = **240.000**.
- Thu ròng người bệnh: 360.000 − 120.000 = **240.000**.
- Tổng tiền đã xác nhận sau khi bảo hiểm trả: 240.000 + 360.000 = **600.000**.

Phiếu thu ban đầu vẫn có giá trị lịch sử là 360.000, không bị sửa còn 240.000. Số ròng 240.000 được hình thành từ hai giao dịch thu và hoàn. Đề nghị bảo hiểm loại D03 vì đã hủy và loại D04 vì căn cứ tính bằng 0, nhưng bảng kê viện phí của lượt vẫn phản ánh D04.

### Sản phẩm đầu ra: hồ sơ bảo hiểm đã chốt

Một hồ sơ đề nghị có phần đầu xác định người được bảo hiểm, lượt khám, cơ sở, bên bảo hiểm, kỳ/lần gửi và phiên bản. Phần dòng xác định khoản phí nguồn, dịch vụ, thời điểm nghiệp vụ, tiền đề nghị và các bằng chứng cần thiết theo thỏa thuận mô phỏng. Danh sách tài liệu kèm theo phải đúng phạm vi, không gom toàn bộ lịch sử người bệnh chỉ vì hệ thống cho phép xuất.

Ví dụ bản chốt tối giản, không phải định dạng tích hợp có thật:

```text
claim_id: YC-071
claim_version: 1
patient_id: HS-100
encounter_id: LK-1007
payer_id: BH-MP
benefit_rule_version: QT-BH-01/v1
allocation_version: PB-071/v2
lines:
  - claim_line: 1
    order_line_id: CD-071/D01
    charge_id: P-071-01
    service_price: 200000
    requested_amount: 120000
    evidence_ref: TH-071-01
  - claim_line: 2
    order_line_id: CD-071/D02
    charge_id: P-071-02
    service_price: 300000
    requested_amount: 240000
    evidence_ref: TH-071-02; KQ-071-02/v1
requested_total: 360000
```

Bản chốt nên lưu thêm người chốt, thời điểm chốt, danh sách bằng chứng và mã nhận diện gói gửi. Nếu có tệp kèm, lưu phiên bản hoặc dấu kiểm tra toàn vẹn để biết tệp nào đã được gửi. Tài liệu thay đổi sau lúc chốt không được tự làm thay đổi gói đã gửi.

Trước khi chốt, hệ thống kiểm tra từng dòng chưa được đề nghị trùng trong hồ sơ khác còn hiệu lực; tổng dòng khớp tổng hồ sơ; số đề nghị không vượt phần được phân bổ theo phiên bản quy tắc áp dụng. Khi gửi lại vì lỗi kết nối, sử dụng cùng mã lần gửi hoặc khóa chống lặp đã thống nhất. Gửi lại cùng một gói không được làm phát sinh yêu cầu thanh toán thứ hai.

### Vì sao chọn thiết kế này và kiểm chứng nhánh ngoại lệ

1. **Nối ở mức dòng, không nối theo tổng tiền:** `YC-071/v1/dòng 2` trỏ đúng `P-071-02`, `CD-071/D02`, `TH-071-02` và `KQ-071-02/v1`. Hai dòng có cùng giá vẫn không bị nhầm; bảng ánh xạ cũng giúp phát hiện một khoản phí bị đưa vào nhiều đề nghị còn hiệu lực.
2. **Chụp phiên bản quy tắc và phân bổ:** `QT-BH-01/v1` cùng `PB-071/v2` giải thích vì sao yêu cầu cuối chỉ là 360.000. Không lấy lại phân bổ ban đầu 640.000 sau khi D03 bị hủy, cũng không để thay đổi quy tắc tương lai tính lại gói đã gửi.
3. **Tách bằng chứng thực hiện khỏi tiền:** D02 cần xác nhận thực hiện và kết quả đã phát hành theo đúng quy tắc mô phỏng. `PT-071` thành công không thay được các bằng chứng đó; phản hồi chấp nhận 360.000 cũng không thay được giao dịch tiền về `TTBH-071`.
4. **Giữ giao dịch gốc khi điều chỉnh:** D03 hủy làm phí giảm 400.000 nhưng chỉ hoàn 120.000 vì đó là phần người bệnh đã nộp cho dòng này. Phiếu thu 360.000, yêu cầu hoàn và xác nhận hoàn 120.000 là các bản ghi riêng, đủ giải thích cả thời điểm trước lẫn sau hoàn.

Bộ quy tắc chấp nhận tối thiểu của sản phẩm mẫu:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| `SP01` | D01, D02 hoàn tất; D02 có KQ v1 đã phát hành; D03 đã hủy; D04 căn cứ bằng 0 | Chốt `YC-071/v1` | Chỉ có D01 120.000 và D02 240.000; tổng 360.000; truy đủ bằng chứng và phiên bản phân bổ |
| `SP02` | D03 đã thu 120.000, được duyệt hủy trước thực hiện nhưng hoàn thất bại | Đối chiếu lại lượt | Phí còn 600.000, người bệnh chịu 240.000; đã thu 360.000 và còn phải hoàn 120.000; D03 không quay lại đề nghị |
| `SP03` | `YC-071/v1` đã chốt tham chiếu `KQ-071-02/v1` | Người có quyền phát hành kết quả v2, không thay đổi dịch vụ/giá/căn cứ | Giữ gói cũ tham chiếu v1, lưu quan hệ thay thế và việc đánh giá ảnh hưởng; không phát sinh phí hay đề nghị mới tự động |

`SP02` và `SP03` là hai nhánh kiểm thử độc lập, không cộng dồn lên tổng cơ sở. Nếu D03 đã bắt đầu thực hiện, quy tắc hoàn toàn bộ cho hủy trước thực hiện không còn áp dụng: chuyển người có thẩm quyền xác định phần đã làm và quy tắc điều chỉnh, không tự giả định số tiền được hoàn.

## Trạng thái tách biệt và điểm chặn

Không nên thiết kế một trường duy nhất như `hoàn tất = có` cho toàn bộ chuỗi. Dòng dịch vụ đã hoàn tất có thể chưa trả kết quả; khoản phí đã thu có thể đang chờ hoàn; hồ sơ đã gửi có thể đang chờ bổ sung.

| Luồng | Trạng thái minh họa | Điểm chặn cần xác định |
|---|---|---|
| Chỉ định | Nháp → đã phát hành → đã hủy hoặc đóng | Chỉ người có quyền mới phát hành/hủy; dịch vụ đã thực hiện không được xóa như chưa tồn tại |
| Thực hiện | Chờ tiếp nhận → đã nhận → đang thực hiện → hoàn tất; hoặc từ chối/dừng | Không xác nhận hoàn tất từ dữ liệu thu tiền |
| Kết quả | Nháp → chờ duyệt → đã duyệt → đã phát hành → bị thay thế | Chỉ bản đã phát hành phù hợp mới được dùng theo quy tắc mô phỏng |
| Phí | Dự kiến → đã ghi nhận → điều chỉnh/đảo một phần hoặc toàn bộ | Chặn thu vượt số phải thu hiện hành nếu không phải tạm ứng được khai báo rõ |
| Giao dịch tiền | Khởi tạo → chờ xác nhận → thành công hoặc thất bại | Yêu cầu hoàn chưa phải tiền đã hoàn; phản hồi thành công lặp không được ghi sổ hai lần |
| Đề nghị BH | Nháp → đã đối chiếu → đã chốt → đã gửi → đã được tiếp nhận | Chặn gửi thiếu liên kết nguồn hoặc có dòng hủy |
| Phản hồi BH | Chờ phản hồi → cần bổ sung, chấp nhận một phần/toàn bộ hoặc từ chối | “Tiếp nhận kỹ thuật” không phải “chấp nhận thanh toán” |
| Công nợ BH | Chưa được xác nhận → đã chấp nhận → đã nhận một phần/toàn bộ | Một khoản chuyển tiền có thể thanh toán nhiều hồ sơ, cần phân bổ có căn cứ |

Đóng lượt khám không được đồng nghĩa với đóng mọi công nợ. Hồ sơ bảo hiểm có thể cần bổ sung sau khi người bệnh đã rời cơ sở. Ngược lại, việc còn công nợ không cho phép người xử lý viện phí tự mở quyền sửa nội dung kết quả.

## Bốn ngoại lệ cần kiểm chứng bằng dữ liệu giả lập

### Đặt trùng lịch: chặn trùng nhưng không xóa mất lịch sử

Giả sử `LH-1007` của `HS-100` giữ tài nguyên `PK-01` trong khoảng 09:00–09:20 ngày giả lập. Một nhân viên khác tạo `LH-1008` cùng người bệnh, cùng tài nguyên, cùng khoảng thời gian.

Hệ thống phải kiểm tra quy tắc trùng lịch đã thống nhất: trùng người bệnh, trùng tài nguyên hoặc cả hai; quy ước khoảng thời gian tiếp giáp có trùng hay không; trạng thái lịch nào còn chiếm chỗ. Trong tình huống này, chọn quy tắc không cho giữ hai lịch còn hiệu lực cùng người bệnh và tài nguyên ở khoảng thời gian chồng nhau.

Kết quả mong đợi là trả về lịch đang có và chặn tạo lịch thứ hai, hoặc yêu cầu người có quyền xử lý ngoại lệ có lý do. Không tự gộp hai lịch chỉ vì họ tên giống nhau. Hai yêu cầu đồng thời cũng phải tuân thủ cùng ràng buộc khi ghi dữ liệu; kiểm tra trên giao diện đơn thuần không đủ.

Việc thử tạo lịch trùng không được tạo thêm lượt khám, chỉ định, phí hoặc yêu cầu BH. Nếu có tạm ứng ở bước đặt lịch, tạm ứng phải gắn đúng lịch/người nộp và được chuyển phân bổ có lưu vết khi đổi lịch, không nhân đôi khoản tiền.

### Gộp hồ sơ trùng: nối danh tính, không gộp chứng từ tài chính tùy tiện

Giả sử sau khi `YC-071/v1` đã gửi, phát hiện `HS-100` và `HS-204` là hai hồ sơ của cùng một người. Quy trình phải kiểm tra căn cứ nhận diện theo quy định nội bộ, được người có thẩm quyền duyệt và chọn hồ sơ chính, không chỉ dựa vào tên hoặc số điện thoại.

Sau gộp, hệ thống giữ ánh xạ `HS-204 → HS-100`, người duyệt, lý do, thời điểm và danh sách hồ sơ liên quan. Chứng từ đã phát hành phải vẫn truy được mã hồ sơ ban đầu và danh tính tại thời điểm phát hành. Màn hình hiện tại có thể hiển thị hồ sơ chính, nhưng không được âm thầm sửa ảnh chụp `YC-071/v1` đã gửi.

Hai lượt khám thực sự đã diễn ra vẫn là hai lượt khám; hai phiếu thu thật vẫn là hai giao dịch. Gộp hồ sơ không đồng nghĩa gộp lượt, xóa phiếu thu hoặc tự hợp nhất các quyền lợi của hai mã bảo hiểm. Phải kiểm tra lại khả năng đề nghị trùng dịch vụ sau gộp. Nếu phát hiện sai danh tính trên hồ sơ đã gửi, chuyển xử lý điều chỉnh có kiểm soát thay vì gửi thêm một hồ sơ mới như không có liên quan.

### Hủy dịch vụ đã thu tiền: tách hủy nghiệp vụ khỏi hoàn tiền

D03 trong tình huống là ví dụ hủy trước thực hiện. Điều kiện kiểm tra gồm chưa bắt đầu, chưa có bằng chứng thực hiện hợp lệ, được phép hủy, số đã thu và số đã hoàn cho dòng. Việc hủy và việc hoàn có thể do hai vai trò thực hiện khác nhau.

Ngay khi hủy được duyệt, D03 bị loại khỏi dòng đủ điều kiện gửi BH và phát sinh điều chỉnh phí 400.000. Yêu cầu hoàn 120.000 được tạo dựa trên phân bổ tiền đã thu cho D03. Khi hoàn thành công mới ghi nhận dòng tiền ra; trước đó phải hiển thị “phải hoàn 120.000”, không báo “đã hoàn”.

Nếu lệnh hoàn bị gửi lại hoặc phản hồi cổng thanh toán đến hai lần, tổng tiền hoàn hợp lệ cho D03 vẫn chỉ là 120.000. Nếu hoàn thất bại, giữ khoản phải hoàn cùng lý do và cơ chế xử lý lại. Không khôi phục dịch vụ chỉ để che số dư hoàn chưa xử lý.

Nếu D03 đã nằm trong hồ sơ bảo hiểm đã gửi, phải xác định trạng thái bên nhận trước khi chọn rút hồ sơ, gửi thay thế hoặc gửi điều chỉnh theo giao thức mô phỏng đã thỏa thuận. Không chỉ sửa cơ sở dữ liệu nội bộ rồi giả định bên bảo hiểm cũng đã nhận thay đổi. Nếu bảo hiểm đã thanh toán, xử lý chênh lệch hoặc hoàn/khấu trừ giữa các bên phải có căn cứ riêng.

### Điều chỉnh kết quả: bản cũ vẫn tồn tại và biết ai đã nhận

Giả sử sau khi phát hành `KQ-071-02/v1`, đơn vị phụ trách phát hiện một lỗi ghi nhận cần sửa. Nội dung chuyên môn của lỗi không thuộc phạm vi bài. Người có quyền tạo `v2`, ghi lý do, tham chiếu `v1`, trải qua bước duyệt và phát hành lại. `v1` được đánh dấu bị thay thế, không bị ghi đè hoặc xóa.

Nhật ký cần trả lời: ai lập sửa đổi, ai duyệt, thời điểm nào, trường nào thay đổi và phiên bản nào đã được phát hành cho từng đối tượng nhận. Trên màn hình tra cứu thường ngày, hiển thị rõ bản mới nhất có hiệu lực và cảnh báo bản cũ; người có quyền vẫn mở được lịch sử.

Nếu `YC-071/v1` đã dẫn đến kết quả `v1`, bản chốt phải tiếp tục chứng minh nó đã dẫn đến `v1`. Lập một việc cần đánh giá ảnh hưởng để quyết định có phải gửi bổ sung hoặc điều chỉnh cho bên bảo hiểm hay không. Việc quyết định dựa trên quy tắc mô phỏng và trách nhiệm được giao, không tự cho rằng sửa kết quả luôn làm đổi phí.

Trong nhánh kiểm thử này, dịch vụ, giá và căn cứ bảo hiểm không đổi nên phí vẫn 600.000, đề nghị vẫn 360.000, người bệnh vẫn chịu 240.000. Chỉ phiên bản kết quả và dấu vết trao đổi thay đổi. Đây là nhánh độc lập với dữ liệu cơ sở, không cộng thêm một lần phí xét nghiệm.

## Quyền truy cập và phân tách trách nhiệm

Quyền cần xét cả hành động, phạm vi đơn vị/lượt khám, trường dữ liệu và trạng thái chứng từ. Việc một nhân viên nhìn được mã kết quả phục vụ đối chiếu không đồng nghĩa được xem mọi nội dung trong kết quả.

| Vai trò giả lập | Cần làm được | Giới hạn điển hình |
|---|---|---|
| Tiếp nhận | Xác minh danh tính, quản lý lịch, mở lượt, phát hiện hồ sơ nghi trùng | Không tự duyệt gộp hồ sơ hoặc thay kết quả đã phát hành |
| Người được phép lập chỉ định | Lập/phát hành chỉ định trong phạm vi phụ trách, đề nghị hủy | Không tự xác nhận giao dịch thu/hoàn tiền |
| Đơn vị thực hiện | Nhận dòng dịch vụ, ghi nhận thực hiện, lập kết quả hoặc cấp phát trong phạm vi được giao | Không sửa giá hoặc tỷ lệ phân bổ bảo hiểm |
| Người duyệt kết quả | Duyệt, phát hành và phê duyệt phiên bản sửa theo quyền được cấp | Không xóa bản cũ để mất lịch sử |
| Thu ngân | Xem thông tin nhận diện tối thiểu, khoản phải thu, lập thu và thực hiện hoàn đã duyệt | Không xem toàn bộ hồ sơ chuyên môn chỉ vì đang thu tiền; không tự duyệt yêu cầu hoàn của mình |
| Bộ phận hồ sơ BH | Xem thông tin và bằng chứng cần cho yêu cầu, đối chiếu, chốt/gửi và xử lý phản hồi | Không sửa kết quả nguồn; không tự coi số bị từ chối là nợ người bệnh |
| Kế toán/đối soát | Phân bổ tiền nhận, kiểm tra chênh lệch, xử lý theo phê duyệt | Không xác nhận dịch vụ chuyên môn chưa có bằng chứng |
| Người duyệt gộp/điều chỉnh | Xét duyệt hành động nhạy cảm trong phạm vi được giao | Phải có lý do và nhật ký; quyền quản trị kỹ thuật không mặc nhiên là quyền nghiệp vụ |

Với tổ chức nhỏ kiêm nhiệm nhiều vai trò, vẫn cần kiểm soát xung đột: có bước duyệt độc lập cho gộp hồ sơ, hoàn tiền và sửa kết quả; nếu phải áp dụng ngoại lệ vận hành thì quy định rõ người chịu trách nhiệm và bước kiểm tra sau. Không dùng một tài khoản chung vì sẽ không thể xác định ai đã hành động.

Các tệp xuất cho bảo hiểm cần được giới hạn theo hồ sơ được phép gửi, có lịch sử ai xuất, gửi cho bên nào và phiên bản nào. Nhật ký truy cập nên ghi mã đối tượng và hành động, tránh sao chép toàn bộ nội dung nhạy cảm vào bản ghi theo dõi chung.

## Đối chiếu số tiền và xử lý chênh lệch

Đối chiếu nên diễn ra ở mức dòng trước khi cộng lên mức lượt và hồ sơ bảo hiểm. Các kiểm tra trọng yếu gồm:

1. Dòng phí nguồn tồn tại và có trạng thái phù hợp với bằng chứng dịch vụ/cấp phát.
2. Dòng hủy không còn số đề nghị hiệu lực; khoản hoàn không vượt khoản đã thu còn có thể hoàn.
3. Tổng phí sau điều chỉnh bằng tổng phân bổ cho người bệnh, bảo hiểm và bên khác nếu có. Phần chưa xác định phải hiển thị riêng, không giấu vào một bên.
4. Tiền người bệnh đã thu trừ tiền đã hoàn, cộng số còn phải thu và trừ số còn phải hoàn, phải bằng phần người bệnh chịu trong mô hình chỉ gồm các khoản của lượt này.
5. Số đã đề nghị, đã chấp nhận và đã thanh toán được lưu riêng; chênh lệch có loại, lý do, người xử lý và trạng thái.
6. Mỗi giao dịch tiền BH được ánh xạ đến đúng hồ sơ/dòng hoặc để ở mục chưa phân bổ. Không tự coi mọi tiền về cùng ngày là tiền của cùng lượt khám.

Ở bước 5 của tình huống, sau hủy nhưng trước hoàn: tiền người bệnh đã thu là 360.000, còn phải hoàn 120.000 và trách nhiệm người bệnh là 240.000. Sau hoàn, thu ròng là 240.000 và số còn phải hoàn bằng 0. Hai thời điểm đều đối chiếu được, nhưng không thể báo cùng một trạng thái dòng tiền.

**Nhánh phản hồi khác, không cộng với kết quả cơ sở:** giả sử BH-MP chỉ chấp nhận 340.000 trên tổng đề nghị 360.000. Khi đó còn 20.000 chưa được chấp nhận. Phần này phải được ghi là chênh lệch đang xử lý cho tới khi có căn cứ kết luận: gửi bổ sung, chấp nhận điều chỉnh phần cơ sở chịu, hay điều chỉnh trách nhiệm của bên khác theo thỏa thuận hợp lệ. Không tự chuyển 20.000 sang người bệnh. Nếu BH mới chuyển 300.000 trong số 340.000 đã chấp nhận thì còn 40.000 đã chấp nhận nhưng chưa thanh toán; đây là một loại chênh lệch khác với 20.000 đang xử lý.

Báo cáo tốt phân biệt được các nhóm: dịch vụ hoàn tất chưa có phí; có phí nhưng thiếu bằng chứng; đã thu nhưng đang phải hoàn; đủ điều kiện nhưng chưa đề nghị; đề nghị bị trùng; cần bổ sung hồ sơ; đã chấp nhận chưa trả; tiền nhận chưa phân bổ; kết quả sửa đổi chưa đánh giá ảnh hưởng.

## Bộ kiểm thử chấp nhận theo dòng chứng từ

| Mã | Dữ kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| `KT01` | Chạy đủ tình huống cơ sở, hủy D03 và hoàn thành công | Phí 600.000; người bệnh chịu/thu ròng 240.000; đề nghị BH 360.000; còn nguyên phiếu thu 360.000 và phiếu hoàn 120.000 |
| `KT02` | Giữ D02 ở trạng thái hoàn tất nhưng kết quả chưa được duyệt/phát hành | Theo QT-BH-01/v1, chặn đưa D02 vào gói gửi; không sửa trạng thái thực hiện thành “chưa thực hiện” |
| `KT03` | Nhân viên cố đưa D03 đã hủy vào đề nghị | Báo lỗi ở đúng dòng; không cho chốt hồ sơ có tiền D03 |
| `KT04` | Thực hiện hoàn 120.000 hai lần do gửi lại cùng yêu cầu | Chỉ một giao dịch hoàn được ghi thành công; tổng hoàn D03 không vượt 120.000 |
| `KT05` | Hủy D03 nhưng giao dịch hoàn thất bại | D03 vẫn hủy; hồ sơ BH vẫn loại D03; hiển thị phải hoàn 120.000, chưa báo đã hoàn |
| `KT06` | Hai yêu cầu đồng thời tạo lịch trùng HS-100/PK-01 | Chỉ một lịch mới đủ điều kiện được giữ nếu chưa có lịch; khi LH-1007 đã tồn tại thì cả hai yêu cầu trùng bị chặn, không phát sinh chứng từ khám/phí |
| `KT07` | Gộp HS-204 vào HS-100 sau khi đã gửi hồ sơ | Truy được mã cũ và mã chính; các lượt và giao dịch không bị gộp/xóa; bản gửi không đổi ngầm |
| `KT08` | Phát hành KQ-071-02/v2 sau bản v1 | Bản v1 vẫn truy vết được; v2 có người lập/duyệt và lý do; xuất hiện việc đánh giá ảnh hưởng hồ sơ đã gửi; tiền không tự đổi |
| `KT09` | Gửi lại cùng YC-071/v1 vì chưa nhận phản hồi | Không tạo đề nghị thanh toán trùng; ghi được lịch sử thử gửi và phản hồi của cùng gói |
| `KT10` | Thu ngân thử sửa tỷ lệ BH hoặc nội dung kết quả | Bị từ chối quyền; không thay đổi số tiền hay kết quả; hành động bị từ chối có dấu vết phù hợp |
| `KT11` | Nhận phản hồi chấp nhận 340.000, tiền về 300.000 ở nhánh độc lập | Tách 20.000 chưa chấp nhận với 40.000 đã chấp nhận chưa trả; không cộng nợ người bệnh tự động |
| `KT12` | Thử gửi D01/D02 lần nữa trong hồ sơ khác còn hiệu lực | Phát hiện trùng qua khoản phí/dòng nguồn, không chỉ qua tổng tiền hoặc mã hồ sơ mới |

Ngoài con số cuối cùng, kiểm thử phải quan sát lịch sử trạng thái và các liên kết chứng từ. Hệ thống có thể cho tổng đúng nhưng vẫn sai nếu xóa phiếu thu ban đầu, ghi đè kết quả hoặc gửi hai yêu cầu bảo hiểm rồi bù trừ thủ công ở báo cáo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng phiếu thu làm dấu hiệu D02 đã hoàn tất | Thu trước bị hiểu thành thực hiện xong, dẫn tới đề nghị thiếu bằng chứng | Sai: “PT thành công → đủ gửi”. Đúng: kiểm tra riêng `TH-071-02` và trạng thái phát hành `KQ-071-02/v1` theo quy tắc giả lập |
| Nối dòng đề nghị bằng họ tên và tổng tiền | Không phân biệt được hai người cùng tên hoặc hai dịch vụ cùng giá | Lưu khóa lượt, dòng chỉ định, khoản phí và tham chiếu bằng chứng; kiểm tra một dòng nguồn trong mọi hồ sơ còn hiệu lực |
| Sửa `PT-071` từ 360.000 thành 240.000 sau hủy D03 | Mất bằng chứng đã thu và không giải thích được dòng tiền ra | Giữ thu gốc 360.000, ghi điều chỉnh phí và `HT-071` 120.000; chỉ trừ thu ròng khi hoàn thành công |
| Gộp HS-204 vào HS-100 rồi xóa mã cũ hoặc gộp luôn hai lượt thật | Nhầm gộp danh tính với hợp nhất sự kiện, làm đứt lịch sử và che đề nghị trùng | Giữ ánh xạ mã cũ–mã chính, người duyệt/lý do; giữ từng lượt, giao dịch và ảnh chụp đã gửi; chạy lại kiểm tra trùng mức dòng |
| Ghi đè kết quả v1 bằng v2 trên mọi hồ sơ đã gửi | Không chứng minh được bên nhận đã nhận bản nào; số liệu lịch sử tự đổi | Tạo v2 có duyệt và lý do, giữ v1, ghi quan hệ thay thế và danh sách nơi đã phát hành; đánh giá ảnh hưởng gói cũ riêng |
| Chuyển 20.000 BH chưa chấp nhận sang nợ người bệnh ngay | Báo cáo khớp tổng nhưng tăng nghĩa vụ sai căn cứ | Ghi 20.000 chênh lệch chờ xử lý, tách khỏi 40.000 đã chấp nhận chưa trả trong nhánh ví dụ; chỉ đổi phân bổ khi có căn cứ và phê duyệt |
| Cho thu ngân tự duyệt hoàn hoặc sửa kết quả để “xử lý nhanh” | Thiếu phân tách trách nhiệm, dễ sai tiền và lộ nội dung ngoài nhiệm vụ | Tách quyền yêu cầu, duyệt, thực hiện hoàn; chặn thu ngân sửa kết quả/tỷ lệ BH; kiểm thử cả hành động bị từ chối và nhật ký |

## Bài thực hành

Sáu bài là các ca độc lập, tăng dần từ chọn dòng và truy vết đến ngoại lệ đồng thời, phân quyền và thiết kế chống trùng. Dữ kiện và quy tắc đều giả lập; không thêm điều kiện bảo hiểm thực tế và không cộng các nhánh với nhau.

1. **Chọn dòng đề nghị.** Trong `LK-1007`, D01 hoàn tất, giá 200.000/căn cứ 150.000; D02 hoàn tất, có kết quả đã phát hành, giá 300.000/căn cứ 300.000; D03 hủy trước thực hiện, giá cũ 400.000/căn cứ 350.000; D04 đã cấp phát, giá 100.000/căn cứ 0. BH chịu 80% căn cứ của dòng đủ điều kiện; không có bên khác. Lập bảng bốn dòng gồm phí còn hiệu lực, phần người bệnh, phần BH và có/không đưa vào `YC-071/v1`; tính ba tổng.
2. **Truy vết phiên bản.** `YC-071/v1/dòng 2` đề nghị 240.000 từ `P-071-02`, nguồn `CD-071/D02`, bằng chứng `TH-071-02` và `KQ-071-02/v1`. Sau gửi, v2 được duyệt và phát hành, không thay đổi dịch vụ/giá/căn cứ. Vẽ chuỗi truy vết, nêu bản tham chiếu trong gói cũ và liệt kê ba thông tin cần bổ sung để quản lý bản sửa.
3. **Hủy và hoàn có gửi lặp.** Lượt ban đầu có phí 1.000.000, BH dự kiến 640.000, người bệnh chịu và đã nộp 360.000. D03 giá 400.000, BH dự kiến 280.000, đã thu người bệnh 120.000; được duyệt hủy trước thực hiện. Lệnh hoàn 120.000 thất bại, sau đó xử lý lại thành công nhưng phản hồi thành công đến hai lần với cùng mã giao dịch. Lập hai dòng đối chiếu: ngay sau hủy/chưa hoàn và sau hoàn thành công; ghi phí, trách nhiệm từng bên, đã thu, đã hoàn, còn phải hoàn. Nêu điều kiện chống ghi hoàn hai lần.
4. **Đặt trùng lịch đồng thời.** `LH-1007` của HS-100 giữ PK-01 ngày 16/04/2026 từ 09:00 đến 09:20. Chỉ lịch còn hiệu lực chiếm chỗ; khoảng thời gian dùng quy ước `[bắt đầu, kết thúc)`, cùng người bệnh và tài nguyên không được chồng nhau. Hai yêu cầu đồng thời tạo lịch 09:10–09:30, một yêu cầu khác tạo lịch 09:20–09:40; tài nguyên không có lịch khác. Viết kết quả kỳ vọng từng nhóm yêu cầu và hai tiêu chí chấp nhận bảo đảm không sinh lượt khám/phí từ yêu cầu bị chặn.
5. **Phân quyền tại một lượt.** Nhân viên A có quyền lập chỉ định và đề nghị hủy; B là người duyệt hoàn; C là thu ngân; D lập và E duyệt/phát hành bản sửa kết quả; không ai có quyền kiêm nhiệm ngoài các quyền nêu trên. D03 đã đủ điều kiện hủy trước thực hiện. Lập bảng ai yêu cầu hủy, ai cần duyệt hủy, ai duyệt/thực hiện hoàn, ai lập/duyệt sửa kết quả. Đánh dấu bước còn thiếu người có quyền và nêu hai hành động phải bị chặn cho C, một cho D.
6. **Gộp danh tính và chống đề nghị trùng.** Sau khi `YC-071/v1` của HS-100 đã gửi và còn hiệu lực với D02/P-071-02 là 240.000, người có quyền xác minh HS-204 là hồ sơ trùng và duyệt gộp về HS-100. Một yêu cầu tạo `YC-099/v1` dưới mã cũ HS-204 lại tham chiếu đúng P-071-02. Thiết kế tối thiểu bốn quy tắc kiểm soát và ba tiêu chí chấp nhận, bao gồm giữ ảnh chụp đã gửi, kiểm tra trùng và hành vi khi người dùng tra cứu mã cũ.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Bảng kết quả là D01: phí 200.000, người bệnh 80.000, BH 120.000, có đề nghị; D02: 300.000, 60.000, 240.000, có đề nghị; D03: 0, 0, 0, không đề nghị; D04: 100.000, 100.000, 0, không đề nghị. Tổng phí 600.000 = người bệnh 240.000 + BH 360.000; tổng đề nghị 360.000. D03 bị hủy còn D04 có căn cứ bằng 0, nên lịch sử viện phí và hồ sơ đề nghị không cần có cùng số dòng.
2. Chuỗi là `YC-071/v1/dòng 2 → P-071-02 → CD-071/D02`, kèm `TH-071-02 → KQ-071-02/v1`. Gói đã gửi tiếp tục giữ tham chiếu v1; bản hiện hành là v2. Ba nhóm thông tin cần bổ sung: quan hệ v2 thay thế v1 cùng lý do; người lập/người duyệt và thời điểm; nơi đã nhận từng phiên bản cùng việc đánh giá ảnh hưởng hồ sơ cũ. Không âm thầm đổi tham chiếu vì phải chứng minh nội dung thực sự đã gửi.
3. Sau hủy/chưa hoàn: phí 600.000; người bệnh chịu 240.000; BH dự kiến 360.000; đã thu 360.000; đã hoàn 0; còn phải hoàn 120.000. Sau thành công: các phần trách nhiệm không đổi, đã thu vẫn 360.000, đã hoàn 120.000, còn phải hoàn 0, thu ròng 240.000. Mã yêu cầu hoàn ổn định qua lần thử lại, từng mã giao dịch thành công chỉ được ghi sổ một lần và tổng hoàn không vượt số có thể hoàn của D03. Phản hồi lặp không phải một giao dịch tiền mới.
4. Cả hai yêu cầu 09:10–09:30 bị chặn vì LH-1007 đã tồn tại và chồng thời gian. Lịch 09:20–09:40 có thể được tạo nếu các điều kiện còn lại hợp lệ, vì kết thúc 09:20 không thuộc khoảng cũ. Tiêu chí 1: khi hai yêu cầu chồng nhau đến đồng thời, kiểm tra tại bước ghi dữ liệu vẫn không tạo lịch trùng. Tiêu chí 2: yêu cầu bị chặn trả về lý do/lịch xung đột và không tạo lượt, chỉ định, phí hoặc đề nghị BH. Lịch hợp lệ cũng không tự chứng minh người bệnh đã được tiếp nhận.
5. A yêu cầu hủy; **chưa có ai được nêu có quyền duyệt hủy**, vì quyền lập chỉ định không tự bao gồm quyền này. Phải bổ sung phân công người duyệt hủy trước khi chuyển bước phụ thuộc. B duyệt số hoàn, C thực hiện hoàn sau duyệt; D lập v2, E duyệt/phát hành v2. Chặn C tự duyệt hoàn và sửa kết quả hoặc tỷ lệ BH; chặn D tự duyệt/phát hành v2. Phân công rõ trách nhiệm quan trọng hơn tên chức danh và không cho phép tài khoản tự mở rộng quyền để hoàn tất quy trình.
6. Bốn quy tắc: giữ ánh xạ HS-204 → HS-100 cùng căn cứ/người duyệt/lý do; không gộp hay xóa các lượt và giao dịch thật; bảo toàn ảnh chụp YC-071/v1 cùng mã danh tính lúc gửi; kiểm tra trùng bằng P-071-02 và dòng nguồn trong mọi đề nghị còn hiệu lực sau khi giải quyết ánh xạ danh tính. Ba tiêu chí chấp nhận: YC-099 bị chặn/chuyển xử lý trùng và không tạo thêm quyền đòi 240.000; tra mã HS-204 thấy hồ sơ chính và lịch sử ánh xạ theo quyền; YC-071/v1 vẫn mở được nguyên bản và truy tới P-071-02. Mã đề nghị hoặc mã hồ sơ mới không biến khoản phí cũ thành một khoản được đề nghị lần nữa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao việc hủy lịch hẹn không đồng nghĩa phải xóa hồ sơ người bệnh hoặc mọi lượt khám của họ?
2. Một phiếu chỉ định có bốn dòng có bắt buộc có đúng bốn bản kết quả không? Vì sao?
3. Ba số “đã đề nghị”, “đã chấp nhận” và “đã thanh toán” trả lời ba câu hỏi khác nhau như thế nào?
4. Nếu bảng giá mới có hiệu lực sau ngày chốt, có nên tự tính lại gói đã gửi không? Phải lưu gì để giải thích số cũ?
5. Vì sao quyền xem mã kết quả để đối chiếu không đồng nghĩa quyền xem toàn bộ nội dung hoặc sửa kết quả?
6. Trong nhánh độc lập đề nghị 360.000, chấp nhận 340.000, tiền về 300.000, vì sao không thể ghi tất cả 60.000 là “BH chưa trả” hoặc “người bệnh còn nợ”?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch hẹn là dự kiến sử dụng một thời điểm/tài nguyên, hồ sơ là danh tính lâu dài, còn lượt khám là một sự kiện tiếp nhận. Hủy một dự kiến không xóa các sự kiện thật đã diễn ra; các điều chỉnh tạm ứng nếu có được xử lý riêng có lưu vết.
2. Không. Một dòng có thể có nhiều lần thực hiện hoặc phiên bản kết quả, còn cấp phát có thể được chứng minh bằng xác nhận cấp phát/giao nhận. Phải mô hình hóa liên kết và loại bằng chứng thay vì ép quan hệ một-một.
3. Đã đề nghị là cơ sở đã gửi yêu cầu bao nhiêu; đã chấp nhận là bên BH đã phản hồi chấp thuận bao nhiêu; đã thanh toán là tiền cơ sở xác nhận nhận được. Ba mốc có thể lệch nhau, nên một trạng thái “xong” chung sẽ che công nợ và chênh lệch.
4. Không tự tính lại vì gói đã chốt phải phản ánh căn cứ lúc phát hành. Lưu phiên bản giá, thời điểm áp dụng, phiên bản quy tắc/phân bổ, số tiền từng dòng và thông tin chốt; thay đổi hợp lệ đi qua điều chỉnh hoặc gói thay thế theo giao thức đã thống nhất.
5. Quyền phải xét cả hành động, trường dữ liệu, phạm vi đơn vị/lượt và trạng thái. Bộ phận đối chiếu có thể chỉ cần biết bản nào đã phát hành; cho xem hoặc sửa toàn bộ sẽ vượt nhiệm vụ và phá phân tách trách nhiệm.
6. Có 20.000 chưa được chấp nhận và 40.000 đã được chấp nhận nhưng chưa trả. Hai khoản cần cách xử lý khác nhau; không có căn cứ nào trong dữ kiện cho phép tự chuyển chúng thành nghĩa vụ người bệnh.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được hồ sơ, lịch hẹn, lượt khám, chỉ định, thực hiện, kết quả, phí và giao dịch tiền bằng khóa riêng.
- [ ] Từ mọi dòng đề nghị truy ngược được khoản phí, dòng nguồn, bằng chứng và đúng phiên bản kết quả đã chốt.
- [ ] D01/D02/D04 sau hủy D03 cho tổng phí 600.000 = người bệnh 240.000 + BH 360.000 theo quy tắc giả lập.
- [ ] Dòng hủy và dòng có căn cứ BH bằng 0 không xuất hiện với số tiền đề nghị dương; gói YC-071/v1 chỉ còn hai dòng, tổng 360.000.
- [ ] Thu gốc 360.000 không bị sửa; hoàn thất bại vẫn hiển thị phải hoàn 120.000, hoàn thành công lặp chỉ ghi một lần.
- [ ] Kiểm tra đặt trùng lịch áp dụng cả khi ghi đồng thời; quy ước khoảng tiếp giáp và trạng thái chiếm chỗ được xác định.
- [ ] Gộp HS-204 giữ ánh xạ, người duyệt, lý do và nguyên bản hồ sơ đã gửi; không xóa/gộp lượt hoặc giao dịch thật.
- [ ] Kết quả v2 giữ quan hệ với v1, người lập/duyệt, lý do, nơi nhận và việc đánh giá ảnh hưởng; không tự đổi phí.
- [ ] Chặn đúng quyền sửa kết quả, thay phân bổ BH, duyệt hoàn và duyệt gộp; nhật ký không sao chép nội dung nhạy cảm dư thừa.
- [ ] Gửi lại cùng gói không tạo yêu cầu thanh toán thứ hai; đổi mã hồ sơ sau gộp không vượt qua kiểm tra trùng dòng nguồn.
- [ ] Phân biệt số đề nghị, chấp nhận, tiền về, tiền chưa phân bổ và các chênh lệch chờ xử lý; không tự đẩy chênh lệch sang người bệnh.
- [ ] Tệp gửi chỉ có dữ liệu/bằng chứng cần thiết cho bên nhận; tên bên nhận, người xuất/gửi và phiên bản được ghi nhận.

## Kết luận vận hành

Một dòng chứng từ đáng tin cậy không chỉ “đi được” từ phiếu chỉ định tới đề nghị bảo hiểm. Nó phải chứng minh đúng người, đúng lượt, đúng dòng dịch vụ, đúng bằng chứng, đúng phiên bản và đúng phần tiền của từng bên. Đặt trùng lịch phải được chặn trước khi tạo chứng từ thừa; gộp danh tính phải giữ lịch sử; hủy dịch vụ phải kéo theo điều chỉnh phí và hoàn tiền có kiểm soát; sửa kết quả phải tạo phiên bản và đánh giá ảnh hưởng. Khi bốn việc này được tách bạch, cơ sở có thể đối chiếu tiền và giải thích từng chênh lệch mà không cần sửa mất dấu chứng từ gốc.

## Tài liệu tham khảo

Các trang chính thức dưới đây thuộc **HL7 FHIR R4, phiên bản 4.0.1**, dùng để đối chiếu khái niệm dữ liệu và trao đổi. Đây không phải căn cứ xác định quyền lợi bảo hiểm Việt Nam, nghĩa vụ thanh toán hay quyết định chuyên môn. Các mã CD/TH/KQ/P/YC trong bài và bản chốt dạng text là mô hình đào tạo, không phải tài nguyên FHIR hợp lệ; khi tích hợp cần đặc tả ánh xạ riêng. Đặc biệt, một ServiceRequest biểu diễn một dịch vụ được yêu cầu, không mặc nhiên tương ứng cả phiếu nhiều dòng.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): Tra cứu phạm vi của yêu cầu dịch vụ, quan hệ với việc thực hiện và báo cáo đầu ra; giúp phân biệt chỉ định với bằng chứng đã hoàn thành.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): Tra cứu vai trò của báo cáo kết quả, thông tin yêu cầu liên quan và các kết quả thành phần; không dùng để hướng dẫn đọc hay xử lý nội dung chuyên môn.
3. [HL7 FHIR R4 — Claim](https://hl7.org/fhir/R4/claim.html): Tra cứu cấu trúc yêu cầu tài chính cùng thông tin hỗ trợ, phân biệt đề nghị thanh toán với các mục đích trao đổi khác.
4. [HL7 FHIR R4 — ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): Tra cứu phản hồi xét duyệt đối với Claim, giúp tách nội dung được chấp nhận khỏi yêu cầu ban đầu.
5. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): Tra cứu phân bổ một khoản thanh toán tới các khoản được chi trả; nêu rõ phản hồi xét duyệt không chứng minh tiền đã được thanh toán.
6. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu hoạt động tạo/sửa/ký một phiên bản dữ liệu cùng tác nhân và nguồn liên quan, phục vụ thiết kế dấu vết cho bản kết quả và gói đã chốt.
