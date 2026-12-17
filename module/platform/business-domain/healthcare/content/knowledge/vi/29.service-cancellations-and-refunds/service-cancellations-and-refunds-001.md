# Phân biệt hủy lịch, hủy chỉ định, điều chỉnh phí và hoàn tiền

> **Trọng tâm bài học:** Phân biệt bốn kết luận độc lập về lịch hẹn, bằng chứng chỉ định từ nguồn ngoài, điều chỉnh phí và khoản hoàn mô phỏng bằng đúng đối tượng, phiên bản và bằng chứng của từng loại. **Nguyên tắc cốt lõi:** Một kết luận không tự lan sang đối tượng khác; phí đã giảm không chứng minh tiền đã hoàn, và phần một bên chịu không chứng minh đã nhận tiền từ bên đó.

## Mục tiêu học tập

- Phân loại được một thông tin “đã hủy” vào đúng một trong bốn quyết định hành chính độc lập.
- Xác định được đối tượng nào thay đổi, đối tượng nào chỉ được liên kết để tra cứu.
- Đối chiếu số liệu giả lập để tách giảm phí, giảm phần từng bên chịu, giảm khoản phải thu và hoàn tiền mô phỏng.
- Chỉ ra bằng chứng còn thiếu khi lịch đã hủy nhưng dữ liệu phí hoặc khoản hoàn chưa có kết luận.
- Kiểm chứng được cách biểu diễn bản tin lặp, bằng chứng mâu thuẫn và giới hạn quyền đọc mà không tự tạo quyết định còn thiếu.

## 1. Phạm vi của bài học

Trong vận hành cơ sở y tế, câu nói “đã hủy rồi” thường thiếu đối tượng: hủy một lịch hẹn, ghi nhận bằng chứng về một chỉ định, giảm số tiền được tính hay xác nhận một khoản tiền đã hoàn? Nếu bốn ý nghĩa bị gộp vào một trạng thái, nhân viên dễ nhìn thấy lịch đã hủy nhưng không biết phí có thay đổi không, hoặc thấy phí đã giảm rồi tưởng tiền đã được trả lại.

Bài học thuộc **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào phân tích dữ liệu và ranh giới trách nhiệm giữa lịch hẹn, tiếp nhận, lượt khám, chỉ định, kết quả, viện phí và phần chi phí từng bên chịu. Không nhắc lại các kỹ thuật BA nền tảng đã có trong BUSINESS_ANALYSIS.

> **Giới hạn thực hành:** Toàn bộ mã, vai trò, số tiền và trạng thái dưới đây đều giả lập. “Hủy chỉ định” chỉ được xem dưới dạng **bằng chứng hành chính giả lập do một nguồn bên ngoài đã xác nhận**, với nội dung chuyên môn được coi là hộp đen. Bài không đưa ra điều kiện hay cách quyết định hủy một chỉ định, không hướng dẫn thao tác hủy dịch vụ hoặc chuyển tiền thật, không sử dụng dữ liệu người bệnh thật và không cung cấp tư vấn tài chính, pháp lý, chẩn đoán hay điều trị.

Bốn quyết định có thể liên quan trong cùng một vụ việc, nhưng **không quyết định nào tự thay thế bằng chứng của quyết định khác**.

## 2. Đặt đúng đối tượng trước khi đọc trạng thái

### 2.1. Sáu đối tượng hay bị nhầm

| Đối tượng | Câu hỏi nghiệp vụ được trả lời | Dữ liệu định danh giả lập | Không được suy ra chỉ từ đối tượng này |
|---|---|---|---|
| Hồ sơ người bệnh | Các bản ghi đang nói về ai? | `SYN-P-029` | Có lịch, đã đến cơ sở hay đã trả tiền |
| Lịch hẹn | Một khoảng hẹn được quản lý như thế nào? | `SYN-APT-101` | Đã có lượt khám, đã có chỉ định hay đã phát sinh phí |
| Lượt khám | Hoạt động tiếp nhận và lượt phục vụ được liên kết vào đâu? | `SYN-ENC-101` | Mọi lịch cùng hồ sơ đều thuộc lượt này |
| Chỉ định tham chiếu | Nguồn ngoài đang tham chiếu yêu cầu nào? | `SYN-REQ-A`, phiên bản nguồn `v3` | Có quyền quyết định nội dung chuyên môn hoặc hủy yêu cầu đó |
| Kết quả | Bản kết quả nào, thuộc phiên bản và liên kết nguồn nào? | `SYN-RES-A/v1` | Kết quả phải bị xóa khi một liên kết khác thay đổi |
| Hồ sơ phí và dòng tiền mô phỏng | Được tính bao nhiêu, bên nào chịu, đã ghi nhận bao nhiêu? | `SYN-FEE-A`, `SYN-REC-01` | Trạng thái của lịch hoặc của chỉ định tham chiếu |

Một hồ sơ có thể có nhiều lịch hẹn. Hai lịch trùng không có nghĩa là hai hồ sơ trùng. Việc phân loại hoặc gộp hồ sơ trùng là một nghiệp vụ riêng, đòi hỏi bằng chứng liên kết và phê duyệt phù hợp trong bài tập tương ứng; nó không phải một cách sửa nhanh lỗi hủy lịch.

Theo mô hình HL7 FHIR R4, Appointment mô tả một cuộc hẹn và có thể dẫn đến một hoặc nhiều Encounter. Đây là cơ sở tham khảo cho việc tách lịch hẹn khỏi lượt khám, không phải quy định rằng mọi hệ thống phải có cùng cấu trúc nội bộ. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html).

### 2.2. Quan hệ nhiều đối tượng không tạo quyền sửa liên đới

Trong bộ dữ liệu học tập:

- `SYN-APT-101` và `SYN-APT-102` có thể cùng trỏ tới `SYN-P-029`.
- Chỉ `SYN-APT-101` liên kết với `SYN-ENC-101`.
- `SYN-REQ-A` và `SYN-REQ-B` có hai dòng phí khác nhau trong cùng bộ đối chiếu.
- Một chứng từ thu mô phỏng có thể được phân bổ cho nhiều dòng phí.
- Một thay đổi phí có thể ảnh hưởng cả phần người bệnh chịu và phần bên chi trả mô phỏng chịu, nhưng không đồng nghĩa cả hai bên đã nộp tiền.

Vì vậy, không thể dùng riêng mã hồ sơ hoặc mã lịch hẹn để kết luận một khoản hoàn mô phỏng thuộc về ai, dòng phí nào hoặc lần thu nào.

## 3. Bốn quyết định hành chính độc lập

### 3.1. Hủy lịch hẹn

**Ý nghĩa trong mô hình:** Một bản ghi lịch hẹn giả lập đã có kết luận hủy theo phạm vi của hệ thống lịch. Quyết định này trả lời câu hỏi về lịch hẹn, không trả lời câu hỏi về tiền.

**Bằng chứng được đọc trong bài:** Mã lịch, phiên bản, mã kết luận giả lập, thời điểm hiệu lực, thời điểm ghi nhận, chủ thể chịu trách nhiệm và liên kết nhật ký.

**Những gì không tự thay đổi:** Hồ sơ người bệnh, lượt khám đã được ghi nhận, bằng chứng chỉ định từ nguồn ngoài, dòng phí, bản kết quả và khoản hoàn mô phỏng.

Ví dụ: Trong hai bản ghi lịch trùng `SYN-APT-101` và `SYN-APT-102`, dữ liệu cho biết `SYN-APT-102` bị hủy vì trùng bản ghi hành chính. Đây chưa phải bằng chứng `SYN-REQ-A` đã có thay đổi, cũng không chứng minh có khoản tiền thu thừa.

### 3.2. Ghi nhận bằng chứng “hủy chỉ định” từ nguồn ngoài

**Ý nghĩa trong mô hình:** Hồ sơ phân tích nhận được một **bằng chứng giả lập đã có kết luận** cho một tham chiếu chỉ định cụ thể. Bài không tạo quyết định hủy, không đánh giá nội dung chuyên môn và không suy diễn điều kiện để có kết luận đó.

**Bằng chứng được đọc trong bài:** Mã nguồn, mã chỉ định tham chiếu, phiên bản nguồn, mã bằng chứng, kết luận hành chính đã xác nhận, thời điểm hiệu lực và dấu vết chủ thể xác nhận. Phần nội dung chuyên môn không nằm trong dữ liệu bài học.

**Những gì không tự thay đổi:** Lịch khác, lượt khám, dòng phí, số dư thu và trạng thái khoản hoàn mô phỏng. Nếu có kết quả đã được ghi nhận, bằng chứng này cũng không phải lệnh xóa kết quả hoặc viết lại lịch sử kết quả.

FHIR R4 mô tả ServiceRequest như một tài nguyên yêu cầu dịch vụ, tách với dữ liệu theo dõi công việc hành chính. Bài chỉ dùng sự phân biệt về đối tượng đó làm tham khảo; `SYN-REQ-A` là tham chiếu học tập, không phải chỉ dẫn gửi hay sửa một ServiceRequest thật. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html).

### 3.3. Điều chỉnh phí

**Ý nghĩa trong mô hình:** Một quyết định phí giả lập xác định thay đổi của số tiền được tính và phần được phân bổ cho từng bên. Dữ liệu điều chỉnh tham chiếu phiên bản phí gốc, không xóa số tiền gốc khỏi lịch sử.

**Bằng chứng được đọc trong bài:** Mã điều chỉnh, dòng phí đích, phiên bản cơ sở, số tiền trước và sau, phần chênh lệch của từng bên, mã quy tắc giả lập và bằng chứng phê duyệt mô phỏng.

**Những gì không tự thay đổi:** Sự tồn tại của khoản thu trước đó và kết luận khoản tiền đã hoàn. Giảm một khoản phải thu chưa thu có thể chỉ làm giảm số còn phải thu, không tạo ra tiền để hoàn.

ChargeItem trong FHIR R4 là dữ liệu hành chính hỗ trợ tính phí và phân bổ chi phí, không phải bản thân một giao dịch chuyển tiền. Invoice tập hợp dữ liệu phí để thể hiện giá trị tính tiền. Hai tài nguyên này là tham khảo để tách dữ liệu phí khỏi dòng tiền, không xác lập chính sách hoàn tiền hoặc quy tắc chứng từ cho ví dụ. [HL7 FHIR R4: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html), [HL7 FHIR R4: Invoice](https://hl7.org/fhir/R4/invoice.html).

### 3.4. Hoàn tiền mô phỏng

**Ý nghĩa trong mô hình:** Hồ sơ dữ liệu ghi nhận một khoản hoàn giả lập có liên kết tới khoản thu giả lập, bên được phân bổ khoản hoàn và bằng chứng kết quả mô phỏng. “Đề nghị hoàn”, “đã duyệt hoàn” và “đã có bằng chứng hoàn” là ba ý nghĩa khác nhau.

**Bằng chứng được đọc trong bài:** Mã hồ sơ hoàn mô phỏng, mã khoản thu nguồn, phần phân bổ được đối chiếu, số tiền giả lập, trạng thái bằng chứng và mã xác nhận mô phỏng.

**Những gì không tự thay đổi:** Phí được tính, lịch hẹn, bằng chứng chỉ định và các khoản phải thu của bên khác. Một khoản hoàn mô phỏng có thể đã được ghi nhận trong khi phần đối chiếu bên chi trả còn đang chờ dữ liệu.

Không có số tài khoản, phương thức chuyển tiền, lệnh thanh toán, màn hình thao tác hay hướng dẫn thực hiện hoàn tiền thật trong bài.

### 3.5. Bảng phân biệt nhanh

| Quyết định giả lập | Đối tượng trực tiếp | Chứng minh được | Chưa chứng minh được |
|---|---|---|---|
| Hủy lịch | Một lịch hẹn và phiên bản của nó | Kết luận trên lịch cụ thể | Chỉ định đã có kết luận; phí đã giảm; tiền đã hoàn |
| Bằng chứng hủy chỉ định từ nguồn ngoài | Một tham chiếu chỉ định và phiên bản nguồn | Nguồn ngoài đã có kết luận được ghi nhận | Có quyền xóa kết quả; có quyết định giảm phí; đã hoàn tiền |
| Điều chỉnh phí | Một hay nhiều dòng phí có phạm vi rõ | Số tiền tính và phân bổ mới theo quyết định giả lập | Có tiền đã thu tương ứng; có bằng chứng tiền đã hoàn |
| Hoàn mô phỏng | Một hồ sơ hoàn và khoản thu nguồn | Kết quả khoản hoàn giả lập được đối chiếu | Lịch, chỉ định hoặc toàn bộ phí của lượt đều đã hủy |

## 4. Quan hệ bằng chứng, không phải chuỗi lệnh tự động

Sơ đồ sau thể hiện các nhóm bản ghi và quan hệ tra cứu. Mũi tên mang nghĩa “có tham chiếu”, không phải “tự động thực hiện bước tiếp theo”.

```mermaid
flowchart LR
    P["Hồ sơ giả lập"] --> A["Lịch hẹn giả lập"]
    P --> E["Lượt khám giả lập"]
    A -. liên kết nếu có .-> E
    E --> O["Tham chiếu chỉ định"]
    X["Bằng chứng giả lập từ nguồn ngoài"] -. tham chiếu và phiên bản .-> O
    O -. liên kết nguồn .-> R["Kết quả có phiên bản"]
    O -. liên kết nghiệp vụ .-> F["Dòng phí giả lập"]
    D["Điều chỉnh phí giả lập"] -. phiên bản cơ sở .-> F
    C["Khoản thu mô phỏng"] -. phân bổ .-> F
    H["Hồ sơ hoàn mô phỏng"] -. khoản thu nguồn .-> C
    H -. bằng chứng phí liên quan .-> D
```

Bốn nhóm dữ liệu có thể có tiến độ khác nhau. Một màn hình chỉ có nhãn “đã hủy” sẽ che mất những trạng thái chờ này. Với mục tiêu phân tích, có thể trình bày một bộ bốn cột:

| Chiều dữ liệu | Ví dụ nhãn hiển thị trong bài | Câu hỏi đọc dữ liệu |
|---|---|---|
| Lịch hẹn | Chưa có kết luận / Có bằng chứng hủy lịch | Kết luận thuộc lịch nào? |
| Bằng chứng nguồn ngoài | Chưa nhận / Chưa đối chiếu / Đã đối chiếu | Đúng tham chiếu và đúng phiên bản nguồn chưa? |
| Phí | Chưa có điều chỉnh / Có điều chỉnh giả lập đã xác nhận | Thay đổi ở dòng nào, bên nào, bao nhiêu? |
| Hoàn mô phỏng | Chưa có hồ sơ / Chờ bằng chứng / Có kết quả mô phỏng / Có sai lệch | Có bằng chứng kết quả hay chỉ có ý định? |

Các nhãn trên là từ vựng nội bộ của bài, không phải bộ mã FHIR và không phải quy định áp dụng tại cơ sở thật. “Chưa nhận bằng chứng” cũng không đồng nghĩa “không có thay đổi ở nguồn”.

## 5. Dữ liệu tối thiểu để đối chiếu một vụ việc giả lập

### 5.1. Khóa liên kết và phạm vi

Một bộ hồ sơ phân tích cần đủ các nhóm dữ liệu sau:

| Nhóm | Nội dung cần nhìn thấy trong bộ dữ liệu học tập | Giá trị phân tích |
|---|---|---|
| Định danh vụ việc | Mã vụ việc giả lập, mã hồ sơ, cơ sở giả lập | Gom thông tin liên quan mà không gom nhầm hồ sơ khác |
| Phạm vi lịch | Mã lịch hẹn cụ thể, liên kết lượt nếu có | Phân biệt hủy một lịch và thay đổi cả lượt |
| Bằng chứng nguồn | Mã bằng chứng, nguồn, tham chiếu chỉ định, phiên bản | Không dùng kết luận của chỉ định A cho chỉ định B |
| Phạm vi phí | Mã dòng phí, phiên bản gốc, mã điều chỉnh, phân bổ từng bên | Giải thích được chênh lệch trước và sau |
| Dữ liệu tiền mô phỏng | Khoản thu nguồn, phân bổ, khoản hoàn mô phỏng, bằng chứng kết quả | Phân biệt nghĩa vụ và tiền đã ghi nhận |
| Dấu vết | Vai trò giả lập, thời điểm hiệu lực, thời điểm nhận, liên kết bản trước | Tái dựng được thứ tự và trách nhiệm |

Không cần đưa bệnh sử hoặc thông tin chuyên môn vào bộ dữ liệu đối chiếu này. Dữ liệu đủ để kiểm tra liên kết không có nghĩa mọi vai trò đều cần xem toàn bộ dữ liệu.

### 5.2. Hai thời điểm và một phiên bản

Cần phân biệt:

- **Thời điểm hiệu lực giả lập:** Mốc được nguồn nêu cho kết luận hành chính.
- **Thời điểm tiếp nhận bằng chứng:** Mốc bộ dữ liệu phân tích ghi nhận bản tin hoặc tài liệu giả lập.
- **Phiên bản đối tượng nguồn:** Căn cứ để biết bản ghi đang nói tới trạng thái nào của cùng một đối tượng.

Một bằng chứng đến muộn không nhất thiết mới hơn bằng chứng đã có. Nếu hai bản tin cùng mã bằng chứng, cùng phiên bản và cùng nội dung được tiếp nhận hai lần, tập dữ liệu phải cho thấy đó là một sự kiện được nhận lặp, không phải hai quyết định phí hoặc hai khoản hoàn. Nếu cùng mã và phiên bản nhưng nội dung khác nhau, đây là sai lệch dữ liệu chưa có kết luận, không phải căn cứ tự chọn một bản.

Không so sánh số phiên bản của các đối tượng khác nhau: `SYN-REQ-A/v3` không có nghĩa “mới hơn” `SYN-FEE-A/v2` theo một thứ tự chung.

## 6. Sản phẩm mẫu: lịch trùng và một dòng phí có thay đổi

### 6.1. Dữ kiện ban đầu

Vụ việc `SYN-CASE-29-01` sử dụng hoàn toàn dữ liệu học tập:

- Hồ sơ: `SYN-P-029`.
- Lịch `SYN-APT-101`: bản ghi được giữ trong bộ dữ liệu; liên kết lượt `SYN-ENC-101`.
- Lịch `SYN-APT-102`: bản ghi trùng; có bằng chứng hủy lịch `SYN-AC-102`.
- Hai tham chiếu nguồn: `SYN-REQ-A` và `SYN-REQ-B`, đều liên kết lượt `SYN-ENC-101`.
- Một bằng chứng bên ngoài đã xác nhận `SYN-OC-A/v3` cho `SYN-REQ-A`. Nội dung chuyên môn không được cung cấp và không được suy luận.
- Không có bằng chứng thay đổi `SYN-REQ-B`.
- Không có bản kết quả trong bộ dữ liệu ca này. Điều đó không được dùng như điều kiện để suy ra quyết định hủy; kết luận nguồn đã là dữ kiện cho sẵn, độc lập.

Đơn vị số tiền dưới đây là **đồng giả lập**, không phải bảng giá hoặc quyền lợi bảo hiểm thực tế. “Bên BH” là nhãn một bên chi trả mô phỏng, không xác nhận phạm vi chi trả của một bảo hiểm thật. Bộ dữ liệu không có thuế, phụ phí, làm tròn hoặc tiền thu chưa phân bổ; không được mang các giả định này sang ca khác.

| Dòng phí ban đầu | Tổng được tính | Phần NB chịu | Phần BH chịu | Đã thu mô phỏng từ NB | Đã thu mô phỏng từ BH |
|---|---:|---:|---:|---:|---:|
| `SYN-FEE-A/v1`, liên kết `SYN-REQ-A` | 600.000 | 200.000 | 400.000 | 200.000 | 0 |
| `SYN-FEE-B/v1`, liên kết `SYN-REQ-B` | 900.000 | 300.000 | 600.000 | 300.000 | 0 |
| **Tổng** | **1.500.000** | **500.000** | **1.000.000** | **500.000** | **0** |

Phần BH chịu 1.000.000 là phân bổ nghĩa vụ giả lập ban đầu, chưa phải số tiền đã nhận. Dữ liệu thu của NB được phân bổ hết vào hai dòng, nên có thể đối chiếu từng dòng thay vì đoán từ tổng tiền thu.

### 6.2. Bốn bản ghi kết luận được cung cấp độc lập

Các dòng dưới là **ảnh chụp dữ liệu để phân tích**, không phải trình tự thao tác hoặc hướng dẫn ra quyết định tại cơ sở y tế.

| Bản ghi giả lập | Nội dung đã được cung cấp | Tác động có thể kết luận từ bản ghi đó |
|---|---|---|
| `SYN-AC-102` | Hủy lịch `SYN-APT-102` vì trùng bản ghi hành chính | Chỉ lịch `102` có kết luận hủy; lịch `101` và lượt `101` không bị suy diễn thay đổi |
| `SYN-OC-A/v3` | Nguồn ngoài xác nhận kết luận về `SYN-REQ-A` | Có bằng chứng cho tham chiếu A; không có kết luận mới cho B hoặc cho tiền |
| `SYN-ADJ-A` | Điều chỉnh phí A từ 600.000 về 0; giảm NB 200.000, giảm BH 400.000 | Phí ròng và phân bổ nghĩa vụ thay đổi theo dữ kiện này, không theo trạng thái lịch |
| `SYN-RF-A` | Hồ sơ hoàn mô phỏng 200.000 gắn khoản thu NB cho A; ban đầu chờ bằng chứng kết quả | Có hồ sơ dự kiến trong mô hình; chưa có căn cứ nói “đã hoàn” |

Quy tắc điều chỉnh phí của ca đã được cho sẵn qua `SYN-ADJ-A`. Người học không được suy ra quy tắc “mọi chỉ định có bằng chứng hủy đều được giảm toàn bộ phí”. Nếu thiếu `SYN-ADJ-A`, kết luận đúng là chưa có dữ kiện để xác định phí mới.

### 6.3. Ảnh chụp sau điều chỉnh phí, trước bằng chứng hoàn mô phỏng

| Dòng phí sau điều chỉnh | Tổng ròng | NB chịu | BH chịu | Thu NB đã ghi nhận | Hoàn NB có bằng chứng kết quả |
|---|---:|---:|---:|---:|---:|
| A | 0 | 0 | 0 | 200.000 | 0 |
| B | 900.000 | 300.000 | 600.000 | 300.000 | 0 |
| **Tổng** | **900.000** | **300.000** | **600.000** | **500.000** | **0** |

Ở thời điểm ảnh chụp này:

- Tổng được tính đã giảm 600.000 theo bản ghi điều chỉnh phí giả lập.
- Phần NB chịu giảm 200.000; có 200.000 thu mô phỏng của NB đang chênh với nghĩa vụ mới của dòng A.
- Phần BH chịu giảm 400.000, làm số phải thu mô phỏng từ BH còn 600.000. Không có 400.000 tiền BH để hoàn vì chưa có khoản thu BH trong dữ liệu.
- Hồ sơ `SYN-RF-A` còn chờ bằng chứng. Câu “đã hoàn 200.000” sẽ sai dù phí A đã bằng 0.

### 6.4. Ảnh chụp có bằng chứng kết quả hoàn mô phỏng

Giả sử bộ dữ liệu tiếp theo có `SYN-RFE-A`: bằng chứng **mô phỏng** xác nhận kết quả 200.000 của hồ sơ `SYN-RF-A`. Không có giao dịch thật nào được thực hiện.

Các đẳng thức đối chiếu của riêng ca này:

```text
Phí ròng = 1.500.000 - 600.000 = 900.000
Nghĩa vụ NB ròng = 500.000 - 200.000 = 300.000
Nghĩa vụ BH ròng = 1.000.000 - 400.000 = 600.000

Thu NB ròng mô phỏng = 500.000 - 200.000 = 300.000
Thu BH ròng mô phỏng = 0
BH còn phải thu mô phỏng = 600.000 - 0 = 600.000

900.000 = 300.000 phần NB + 600.000 phần BH
900.000 = 300.000 thu ròng mô phỏng + 600.000 còn phải thu mô phỏng
```

Chênh lệch nghĩa vụ NB ở ảnh chụp trước đã được giải thích bởi bằng chứng hoàn mô phỏng ở ảnh chụp sau. Lịch `SYN-APT-102` không phải nguồn chứng minh các đẳng thức này. Bằng chứng `SYN-OC-A/v3` cũng không thay thế bản ghi điều chỉnh phí hay bằng chứng kết quả khoản hoàn.

Nếu bản tin `SYN-RFE-A` xuất hiện lần hai với cùng danh tính sự kiện và cùng nội dung, số hoàn có bằng chứng vẫn là 200.000, không phải 400.000. Nếu nó tham chiếu khoản thu của B, bộ dữ liệu có sai lệch liên kết và chưa đủ căn cứ đối chiếu A.

### 6.5. Những gì ca này không chứng minh

Ca không chứng minh hủy lịch luôn miễn phí, không xác lập điều kiện hoàn tiền, không xác nhận ai có quyền lợi bảo hiểm và không mô tả cách chuyển tiền. Bộ số liệu cũng không thể dùng để quyết định sửa một chứng từ thật. Nó chỉ giúp kiểm tra sự độc lập của bốn loại kết luận và tính nhất quán của dữ liệu giả lập.

### 6.6. Đầu ra hoàn chỉnh của phiếu phân tích

Phiếu sau tóm tắt ảnh chụp cuối của ca, khi đã có bằng chứng mô phỏng `SYN-RFE-A` khớp hồ sơ hoàn A và khoản thu NB đã phân bổ cho A. Cột căn cứ giúp người đọc phân biệt dữ kiện được cung cấp với số tổng hợp được tính từ dữ kiện đó.

| Thành phần đầu ra | Kết luận trong phiếu | Căn cứ và giới hạn |
|---|---|---|
| Lịch hẹn | `SYN-APT-102` có bằng chứng hủy; giữ nguyên liên kết lịch `101` với lượt `101` | `SYN-AC-102` chỉ thuộc lịch `102`; không gộp hồ sơ người bệnh |
| Tham chiếu chỉ định | A có bằng chứng nguồn ngoài tại `v3`; B chưa có bằng chứng thay đổi | `SYN-OC-A/v3` là dữ kiện hành chính có sẵn; không diễn giải nội dung chuyên môn |
| Phí và phân bổ | A ròng 0; B ròng 900.000, gồm NB 300.000 và BH 600.000 | `SYN-ADJ-A` cùng phiên bản phí cơ sở; không lấy trạng thái lịch làm quy tắc tính phí |
| Khoản hoàn mô phỏng | A có kết quả 200.000; tổng thu NB ròng mô phỏng 300.000 | `SYN-RF-A` và `SYN-RFE-A` liên kết đúng khoản thu cho A; không nhân đôi bản tin nhận lặp |
| Phần BH | Nghĩa vụ ròng và còn phải thu mô phỏng 600.000; đã thu 0, đã hoàn 0 | Phân bổ sau điều chỉnh và dữ liệu thu BH bằng 0; không xác lập quyền lợi bảo hiểm thật |
| Ranh giới kết quả, quyền đọc và dấu vết | Ca không có bản kết quả; lịch sử phí gốc, điều chỉnh và bằng chứng được giữ theo phạm vi vai trò | Không suy ra điều kiện hủy từ việc thiếu kết quả; vai trò điều phối lịch không cần xem dữ liệu phí chi tiết |

### 6.7. Vì sao chọn cấu trúc này?

1. **Tách bốn chiều trạng thái:** Phiếu vẫn trình bày được trường hợp lịch đã có kết luận nhưng khoản hoàn đang chờ. Một cờ chung sẽ làm mất khác biệt giữa ảnh chụp 6.3 và 6.4.
2. **Đối chiếu theo dòng và từng bên:** Phân bổ khoản thu NB cho A, B giải thích vì sao chỉ 200.000 thuộc hồ sơ hoàn A; nghĩa vụ BH giảm không tạo ra khoản tiền BH đã nhận.
3. **Gắn kết luận với bằng chứng và phiên bản cơ sở:** Dòng phí gốc cùng điều chỉnh được giữ để giải thích mức giảm 600.000. Không lấy bản tin đến sau làm bằng chứng tự động thay thế bản cũ thuộc đối tượng khác.
4. **Tách quyền đọc khỏi quyền quyết định:** Phiếu cho mỗi vai trò xem dữ liệu hành chính đủ dùng theo mục 7; nó không cấp quyền hủy chỉ định, sửa kết quả hay thực hiện thanh toán.

### 6.8. Tiêu chí nghiệm thu dữ liệu mẫu và nhánh ngoại lệ

Các tiêu chí Given–When–Then dưới đây kiểm tra **bản trình bày dữ liệu giả lập**, không mô tả thao tác trên hệ thống thật. Các biến thể là từng phép kiểm độc lập, không cộng thêm tiền vào ca gốc.

| Mã | Given: dữ kiện đầu vào | When: tình huống phân tích | Then: đầu ra đạt yêu cầu |
|---|---|---|---|
| AC-01 | Chỉ có `SYN-AC-102` trong biến thể kiểm tra | Đọc kết luận lịch | Chỉ lịch `102` có bằng chứng hủy; không suy ra thay đổi lượt, tham chiếu chỉ định, phí hay khoản hoàn |
| AC-02 | Có bằng chứng nguồn A nhưng thiếu `SYN-ADJ-A` | Đọc kết luận phí | Hiển thị chưa có dữ kiện điều chỉnh phí; không tự đặt phí A bằng 0 |
| AC-03 | Đủ dữ kiện ảnh chụp 6.3, chưa có `SYN-RFE-A` | Đối chiếu NB | Nghĩa vụ NB 300.000; thu ròng có bằng chứng 500.000; chênh 200.000 và hồ sơ hoàn còn chờ được trình bày riêng |
| AC-04 | Đủ dữ kiện 6.4 và nhận lại chính sự kiện `SYN-RFE-A` cùng nguồn, phiên bản, nội dung | Đối chiếu bản tin lặp | Tổng hoàn có bằng chứng vẫn 200.000; tổng thu NB ròng vẫn 300.000; giữ dấu vết hai lần tiếp nhận |
| AC-05 | Bằng chứng cho hồ sơ A lại tham chiếu khoản thu phân bổ cho B | Kiểm tra liên kết | Gắn sai lệch chưa đối chiếu cho bằng chứng đó; không dùng nó để kết luận A đã hoàn, không tự chuyển khoản thu B sang A |
| AC-06 | Một mã bằng chứng cùng nguồn và phiên bản có hai nội dung khác nhau | Kiểm tra mâu thuẫn | Giữ cả bản đã nhận và dấu vết, chỉ rõ kết luận bị tranh chấp; không tự lấy bản đến sau hoặc báo tổng hoàn cuối đã xác nhận |

## 7. Truy vết và quyền nhìn thấy từng loại dữ liệu

### 7.1. Dấu vết không bị thay bằng một cờ cuối cùng

Một hồ sơ phân tích cần giữ được:

- Bản ghi ban đầu và liên kết tới bản ghi thay đổi.
- Chủ thể, vai trò và phạm vi giả lập của từng kết luận.
- Mã bằng chứng, phiên bản nguồn và thời điểm tiếp nhận.
- Dòng phí đích, phân bổ trước/sau và số chênh lệch.
- Khoản thu nguồn và bằng chứng kết quả cho từng khoản hoàn mô phỏng.
- Sai lệch chưa giải quyết và lý do hồ sơ còn ở trạng thái chờ.

Nếu chỉ lưu một cờ `đã_hủy = có`, người đọc không tái dựng được lịch nào thay đổi, tiền thuộc bên nào hay hồ sơ nào chưa đủ bằng chứng. Nếu chỉ lưu số tiền ròng, người đọc cũng không phân biệt được “chưa từng thu” với “đã thu rồi có khoản hoàn mô phỏng”.

AuditEvent của FHIR R4 là một tham khảo về bản ghi nhật ký phục vụ kiểm toán an ninh. Trong bài, nhật ký truy cập và dữ liệu đối chiếu phí là hai nhóm có mục đích khác nhau: một dòng nhật ký ghi nhận truy cập không tự chứng minh khoản hoàn đã có kết quả. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 7.2. Ma trận quyền đọc giả lập

Ma trận này phục vụ bài phân tích, không cấp quyền cho nhân viên hoặc hệ thống thật.

| Vai trò học tập | Phạm vi thông tin đủ dùng | Phạm vi không mặc nhiên được thấy hoặc quyết định |
|---|---|---|
| Điều phối lịch | Mã lịch, liên kết lượt cần thiết, bằng chứng hủy lịch | Nội dung chuyên môn, toàn bộ dữ liệu bảo hiểm, dữ liệu hoàn không liên quan |
| Đối soát bằng chứng nguồn | Nguồn, tham chiếu, phiên bản, kết luận hành chính đã có | Tự quyết định hoặc thay nội dung chỉ định |
| Đối chiếu phí | Dòng phí, bằng chứng hành chính tối thiểu, phân bổ NB/BH | Tự suy ra kết luận nguồn hoặc xem nội dung kết quả không cần thiết |
| Đối chiếu khoản hoàn mô phỏng | Khoản thu nguồn, chênh lệch được giải thích, mã bằng chứng kết quả | Sửa lịch, sửa kết quả, thay phân bổ BH không có căn cứ |
| Kiểm tra độc lập | Chuỗi liên kết, phiên bản và nhật ký theo phạm vi | Tự tạo bằng chứng còn thiếu hoặc xóa lịch sử |

Một người có thể đảm nhiệm nhiều vai trò trong dữ liệu giả lập nhưng các loại trách nhiệm vẫn phải tách rõ. Mã hồ sơ cần hiển thị không đồng nghĩa phải hiển thị tên, địa chỉ, tài khoản hoặc toàn bộ hồ sơ. Bộ dữ liệu thực hành không chứa các thông tin thật đó.

### 7.3. Kết quả có phiên bản là một ranh giới riêng

Trong một ca độc lập khác, giả sử có `SYN-RES-X/v1` và một phiên bản điều chỉnh `SYN-RES-X/v2` do nguồn ngoài cung cấp. Bài chỉ xét mã, phiên bản và quan hệ thay thế, không xét nội dung chuyên môn.

Bằng chứng hủy lịch hoặc bằng chứng về tham chiếu chỉ định không cho phép kết luận phải xóa `v1`. Chuỗi `v1 → v2` và căn cứ nguồn cần còn truy vết trong bộ dữ liệu. Điều chỉnh phí hoặc hoàn mô phỏng cũng không được dùng thay bằng chứng điều chỉnh kết quả. Ca kết quả này không có số tiền và không cộng vào ca `SYN-CASE-29-01`.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả trong mô hình | Cách sửa cụ thể |
|---|---|---|
| Một lịch trong cặp lịch trùng có bằng chứng hủy nhưng ghi “cả lượt và mọi dòng phí đều đã hủy” | Dùng chung một cờ cho các đối tượng; che mất lịch được giữ và phí chưa có kết luận | Giới hạn kết luận vào mã lịch; trình bày riêng bằng chứng nguồn, phí và khoản hoàn, như AC-01 |
| Có bằng chứng nguồn ngoài cho A rồi đặt phí A bằng 0 | Coi kết luận chỉ định là quy tắc phí; tạo mức giảm không có căn cứ | Nếu thiếu quyết định phí giả lập, ghi “chưa có dữ kiện điều chỉnh”; chỉ tính mức mới từ `SYN-ADJ-A` đã được cung cấp |
| Phí giảm nhưng chưa từng thu, vẫn ghi hoàn bằng mức giảm | Nhầm nghĩa vụ với tiền đã nhận; tạo một khoản hoàn không có khoản thu nguồn | Tách số còn phải thu khỏi số hoàn có bằng chứng; với Bài A, phí ròng 0 nhưng thu và hoàn đều 0 |
| Giảm phần BH 400.000, chưa thu BH, vẫn ghi “hoàn BH 400.000” | Nhầm bên chịu phí với bên đã nộp; làm sai số thu ròng BH | Trong ca mẫu, ghi nghĩa vụ BH còn 600.000, thu BH 0, hoàn BH 0; không suy ra quyền lợi bảo hiểm |
| Có hồ sơ hoàn và bằng chứng phê duyệt mô phỏng thì ghi đã hoàn xong | Bỏ qua bằng chứng kết quả; thu ròng bị giảm sớm | Giữ nhãn “chờ bằng chứng”; ảnh chụp 6.3 còn thu NB 500.000 và chênh 200.000 |
| Nhận lại bằng chứng kết quả rồi cộng khoản hoàn lần hai | Đếm số lần tiếp nhận thay số sự kiện độc lập; làm tổng hoàn tăng gấp đôi | Đối chiếu nguồn, danh tính sự kiện, phiên bản và nội dung; một `SYN-RFE-A` nhận lặp chỉ đóng góp 200.000 |
| Cùng mã, nguồn và phiên bản nhưng khác nội dung, lấy bản đến sau làm đúng | Coi thứ tự nhận là thẩm quyền sửa; che mâu thuẫn và làm mất căn cứ kiểm tra | Giữ hai bản, gắn sai lệch chưa đối chiếu và phạm vi kết luận bị ảnh hưởng; không tự chọn số tiền cuối |
| Bản tin lịch đến sau bản tin phí nên viết lại phí theo lịch | Trộn thời điểm hiệu lực với thời điểm nhận và trộn đối tượng; xóa mất điều chỉnh độc lập | Giữ hai thời điểm cho từng bằng chứng; so phiên bản trong đúng đối tượng, không so `REQ/v3` với `FEE/v2` |
| Kết quả có bản điều chỉnh thì xóa bản cũ vì “đã hủy” | Gộp chuỗi kết quả với lịch hoặc tiền; không còn tái dựng được nguồn thay đổi | Giữ quan hệ `SYN-RES-X/v1 → v2` cùng căn cứ nguồn và giới hạn quyền đọc; không sửa nội dung chuyên môn |

## 8. Câu hỏi phân tích cần tách khi đọc yêu cầu “hủy và hoàn”

Các câu hỏi sau dùng để làm rõ mô hình dữ liệu giả lập, không phải chỉ dẫn thao tác hủy hoặc thanh toán:

1. Đề bài đang nói tới một lịch hẹn, một tham chiếu chỉ định, một dòng phí hay một hồ sơ hoàn mô phỏng?
2. Kết luận được cung cấp bởi nguồn nào, thuộc đúng mã và phiên bản nào?
3. Có kết luận độc lập về phí chưa, hay người đọc đang suy từ trạng thái lịch?
4. “Bên chịu phí” và “bên đã nộp tiền” có phải cùng một bên trong dữ liệu này không?
5. Số tiền là phí gốc, điều chỉnh, nghĩa vụ ròng, thu mô phỏng hay hoàn mô phỏng có bằng chứng?
6. Có dòng phí hoặc bên chi trả khác cùng vụ việc nhưng không thuộc phạm vi thay đổi không?
7. Trạng thái chờ là chưa có quyết định, chưa nhận bằng chứng hay nhận được bằng chứng mâu thuẫn?
8. Nếu có kết quả hoặc hồ sơ trùng, đó có phải một nghiệp vụ riêng cần chuỗi bằng chứng riêng không?
9. Người xem có đủ thông tin để hiểu chênh lệch mà không cần xem nội dung chuyên môn không?

Một yêu cầu phân tích đủ rõ cần diễn đạt được đối tượng, bằng chứng và phạm vi. Ví dụ: “Trong dữ liệu giả lập, lịch 102 đã có bằng chứng hủy; phí A đã có điều chỉnh; hồ sơ hoàn A còn chờ bằng chứng kết quả.” Câu này chính xác hơn “ca này đã hủy và hoàn xong”.

## Bài thực hành

Không cộng số liệu giữa các bài hoặc với ca xuyên suốt. Tất cả số tiền là đồng giả lập; người học chỉ tạo phiếu phân tích trên giấy hoặc dữ liệu học tập, không thực hiện giao dịch hay xác lập quyền lợi bảo hiểm. Các bài đi từ phân loại cơ bản đến xử lý bằng chứng biên và thiết kế phiếu tổng hợp.

### Bài A: Không có khoản thu

Một lịch giả lập có bằng chứng hủy. Dòng phí riêng của ca có phí ban đầu 250.000, toàn bộ do NB chịu; dữ liệu xác nhận điều chỉnh giảm 250.000. Tổng thu mô phỏng và tổng hoàn mô phỏng đều bằng 0.

Cần giải thích:

- Kết luận nào thuộc lịch và kết luận nào thuộc phí?
- Vì sao mức điều chỉnh 250.000 không phải bằng chứng có khoản hoàn 250.000?
- Những thông tin nào vẫn chưa có nếu ai đó hỏi về tham chiếu chỉ định?

**Đầu ra:** Một phiếu bốn chiều kết luận, kèm phí ròng, thu ròng và tổng hoàn có bằng chứng của ca; đánh dấu chiều chưa có dữ kiện.

### Bài B: Có dự kiến nhưng chưa có kết quả

Một ca giả lập khác có nghĩa vụ NB ban đầu 450.000 và thu NB mô phỏng 450.000. Quyết định phí giả lập giảm nghĩa vụ NB còn 300.000. Có hồ sơ hoàn mô phỏng 150.000 nhưng chưa có bằng chứng kết quả; không có dữ kiện lịch hoặc tham chiếu chỉ định.

Cần giải thích:

- Thu NB ròng đã có bằng chứng tại ảnh chụp này là bao nhiêu?
- Chênh lệch nào cần thể hiện bên cạnh hồ sơ đang chờ?
- Vì sao không được kết luận lịch hoặc chỉ định đã hủy?

**Đầu ra:** Một dòng đối chiếu gồm nghĩa vụ NB ròng, thu NB ròng có bằng chứng, chênh lệch và nhãn hồ sơ hoàn; thêm một câu giới hạn kết luận về lịch và chỉ định.

### Bài C: Bản tin lặp và bằng chứng mâu thuẫn

Ca độc lập `SYN-CASE-C` có hồ sơ hoàn mô phỏng `SYN-RF-C` dự kiến 120.000, gắn đúng khoản thu nguồn đã được phân bổ 120.000 cho dòng phí C. Bộ dữ liệu đã có điều chỉnh phí giả lập tương ứng; không cần suy ra bất kỳ điều kiện hoàn nào. Chỉ xét ba ảnh chụp kế tiếp:

| Ảnh chụp | Bằng chứng đã tiếp nhận |
|---|---|
| C1 | Nguồn `SYN-SRC-C`, sự kiện `SYN-RFE-C`, phiên bản `v1`, kết quả mô phỏng 120.000; khớp hồ sơ và khoản thu C |
| C2 | Thêm một lần tiếp nhận đúng sự kiện, nguồn, phiên bản và nội dung của C1 |
| C3 | Thêm bản có cùng nguồn, sự kiện và phiên bản nhưng số tiền là 140.000; không có bằng chứng nào giải thích sự khác biệt |

**Yêu cầu và đầu ra:** Lập bảng ba dòng, mỗi dòng ghi số sự kiện không mâu thuẫn có thể dùng đối chiếu, tổng hoàn có bằng chứng hoặc nhãn chưa xác nhận, và dấu vết cần giữ. Giải thích vì sao ở C2 không cộng 240.000 và ở C3 không chọn bản đến sau hoặc cộng các bản. Không sửa dữ liệu nguồn để làm khớp số.

### Bài D: Thiết kế phiếu tổng hợp nhiều bên chịu

Ca độc lập `SYN-CASE-D` có lịch được giữ `SYN-APT-D1` liên kết lượt `SYN-ENC-D`; lịch trùng `SYN-APT-D2` có bằng chứng hủy riêng `SYN-AC-D2`. Nguồn ngoài cung cấp bằng chứng hành chính `SYN-OC-D/v2` cho tham chiếu `SYN-REQ-D`; nội dung chuyên môn không được cung cấp. Các dữ kiện này độc lập với dữ kiện phí sau:

| Dữ kiện giả lập đã được cung cấp | Tổng phí | NB chịu | BH chịu | Thu NB | Thu BH |
|---|---:|---:|---:|---:|---:|
| Dòng phí D ban đầu | 800.000 | 300.000 | 500.000 | 300.000 | 0 |
| Mức giảm theo `SYN-ADJ-D` đã xác nhận | 200.000 | 100.000 | 100.000 | Không phải thay đổi khoản thu | Không phải thay đổi khoản thu |

Ảnh chụp D1 có hồ sơ hoàn mô phỏng `SYN-RF-D` 100.000 gắn khoản thu NB cho D, đang chờ bằng chứng kết quả. Ảnh chụp D2 có thêm `SYN-RFE-D` khớp hồ sơ, khoản thu và số tiền 100.000. Không có khoản thu, khoản hoàn, thuế hay phụ phí nào khác trong ca.

**Yêu cầu và đầu ra:**

1. Tạo phiếu bốn chiều kết luận cho D1 và D2, giữ rõ lịch nào thay đổi và phạm vi của bằng chứng nguồn ngoài.
2. Tính phí ròng, phần NB/BH chịu, thu NB ròng, phần BH còn phải thu mô phỏng và chênh lệch NB tại mỗi ảnh chụp; viết đẳng thức đối chiếu cuối.
3. Chọn thông tin tối thiểu trong phiếu cho vai trò điều phối lịch và vai trò đối chiếu phí theo ma trận học tập ở mục 7; nêu thông tin không cần hiển thị.
4. Viết hai tiêu chí Given–When–Then: một tiêu chí không suy khoản hoàn từ trạng thái lịch; một tiêu chí giữ khoản hoàn ở trạng thái chờ khi thiếu `SYN-RFE-D`.

<details>
<summary>Đáp án gợi ý Bài thực hành A–D</summary>

**Bài A**

- Lịch có bằng chứng hủy; phí ròng bằng `250.000 − 250.000 = 0` theo quyết định phí riêng. Hai kết luận có căn cứ độc lập.
- Thu mô phỏng bằng 0, hoàn mô phỏng bằng 0 nên thu ròng bằng 0. Không có khoản thu để suy ra khoản hoàn 250.000; mức giảm chỉ giải thích nghĩa vụ đã giảm.
- Chưa có dữ kiện về tham chiếu chỉ định nên chiều bằng chứng nguồn phải ghi chưa có dữ kiện, không tự kết luận đã hủy. Chiều khoản hoàn ghi không có khoản hoàn được cung cấp, không phải “đã hoàn 250.000”.

**Bài B**

Nghĩa vụ ròng là 300.000; thu ròng có bằng chứng vẫn là `450.000 − 0 = 450.000` vì chưa có kết quả hoàn mô phỏng. Chênh lệch `450.000 − 300.000 = 150.000` được trình bày cạnh hồ sơ 150.000 đang chờ, không báo là đã hoàn. Không có bằng chứng thuộc lịch hoặc chỉ định nên không có kết luận về hai đối tượng đó. Phân biệt này tránh làm giảm sớm số thu ròng chỉ vì đã có dự kiến hoàn.

**Bài C**

| Ảnh chụp | Kết luận đối chiếu | Dấu vết và lý do |
|---|---|---|
| C1 | Một sự kiện có nội dung nhất quán; tổng hoàn mô phỏng có bằng chứng 120.000 | Giữ nguồn, mã sự kiện, phiên bản, khoản thu nguồn, hồ sơ đích, số tiền và lần tiếp nhận đầu |
| C2 | Vẫn một sự kiện; tổng vẫn 120.000 | Giữ thêm lần tiếp nhận lặp, nhưng không coi đó là khoản hoàn thứ hai; 240.000 sẽ đếm hai lần cùng kết quả |
| C3 | Sự kiện đang có mâu thuẫn nội dung; chưa xác nhận tổng cuối từ tập bằng chứng hiện tại | Giữ cả nội dung 120.000 và 140.000, ghi rõ phạm vi tranh chấp và mốc ảnh chụp; C2 là ảnh chụp nhất quán trước đó, không phải cách bỏ qua mâu thuẫn hiện tại |

Tổng 260.000 hoặc việc lấy riêng 140.000 đều không có căn cứ: số lần tiếp nhận và thứ tự đến không tạo thêm quyết định hay quyền sửa nội dung cùng phiên bản. Cần biểu diễn sai lệch, không tự tạo một bằng chứng mới để giải quyết nó.

**Bài D**

- Ở cả D1 và D2, chỉ lịch D2 có bằng chứng hủy; lịch D1 vẫn được giữ và liên kết lượt D. Chiều tham chiếu chỉ định chỉ ghi nguồn ngoài đã cung cấp `SYN-OC-D/v2`; không quyết định nội dung chuyên môn.
- Phí ròng là `800.000 − 200.000 = 600.000`; NB chịu `300.000 − 100.000 = 200.000`; BH chịu `500.000 − 100.000 = 400.000`. Các số này đến từ `SYN-ADJ-D`, không từ lịch D2 hay bằng chứng nguồn ngoài.

| Chỉ số | Ảnh chụp D1 | Ảnh chụp D2 |
|---|---:|---:|
| Thu NB ròng mô phỏng | 300.000 | 200.000 |
| Chênh giữa thu NB ròng và nghĩa vụ NB | 100.000 | 0 |
| BH còn phải thu mô phỏng | 400.000 | 400.000 |
| Tổng hoàn NB có bằng chứng kết quả | 0 | 100.000 |

Ở D1, khoản hoàn 100.000 còn chờ; tổng thu ròng 300.000 cộng BH chưa thu 400.000 vượt phí ròng 600.000 đúng 100.000 chênh đang được giải thích, không được bỏ qua chênh này. Ở D2: `600.000 = 200.000 phần NB + 400.000 phần BH = 200.000 thu ròng mô phỏng + 400.000 còn phải thu mô phỏng`. Thu BH vẫn 0 nên không có khoản hoàn BH.

Vai trò điều phối lịch cần mã D1, D2, liên kết lượt cần thiết và bằng chứng `SYN-AC-D2`; không cần chi tiết tiền hay nội dung chuyên môn. Vai trò đối chiếu phí cần mã dòng D, phiên bản cơ sở, `SYN-ADJ-D`, phân bổ trước/sau và bằng chứng hành chính tối thiểu; không cần nội dung kết quả. Đây là phạm vi đọc của mô hình học tập, không cấp quyền thực hiện hành động.

Hai tiêu chí có thể viết:

1. **Given** chỉ có bằng chứng hủy lịch D2, **When** lập cột khoản hoàn, **Then** ghi chưa có dữ kiện về khoản hoàn, không tự suy ra 100.000 từ lịch.
2. **Given** đủ dữ kiện D1 và chưa có `SYN-RFE-D`, **When** tính thu NB ròng, **Then** giữ thu NB ròng 300.000, hồ sơ hoàn chờ 100.000 và chênh lệch 100.000 hiển thị riêng, vì dự kiến không phải kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Hai lịch trùng cùng tham chiếu một hồ sơ có đủ căn cứ kết luận hai hồ sơ người bệnh trùng nhau không? Vì sao?
2. “Chưa nhận bằng chứng thay đổi” khác gì “nguồn đã xác nhận không có thay đổi” trong một phiếu phân tích?
3. Vì sao không so `SYN-REQ-A/v3` với `SYN-FEE-A/v2` để chọn một “trạng thái mới nhất” cho toàn vụ việc?
4. Nhật ký ghi người dùng đã xem hồ sơ hoàn có chứng minh khoản hoàn đã có kết quả không? Cần phân biệt hai loại bằng chứng nào?
5. Theo ma trận học tập, vai trò điều phối lịch cần thấy gì để biết một lịch cụ thể có bằng chứng hủy? Vì sao không cần toàn bộ dữ liệu phí?
6. Khi nguồn ngoài cung cấp bản kết quả điều chỉnh `v2`, một bằng chứng hủy lịch hoặc điều chỉnh phí có cho phép xóa `v1` trong bộ dữ liệu phân tích không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Hai mã lịch trùng lịch có thể cùng thuộc đúng một hồ sơ. Gộp hồ sơ trùng là nghiệp vụ khác, cần bằng chứng định danh và phê duyệt riêng; lỗi lịch không xác lập lỗi hồ sơ.
2. **Chưa nhận là thiếu dữ kiện tại nơi phân tích**, không khẳng định nguồn đã hoặc chưa thay đổi. Xác nhận không có thay đổi là một kết luận có nguồn, phạm vi và phiên bản cần ghi rõ; hai nhãn không được thay cho nhau.
3. **Phiên bản chỉ có nghĩa trong chuỗi của đúng đối tượng và nguồn.** `v3` của tham chiếu chỉ định không thay `v2` của dòng phí; cần bốn chiều trạng thái và liên kết bằng chứng thay vì một số phiên bản chung.
4. **Không.** Nhật ký truy cập chứng minh sự kiện truy cập theo phạm vi được ghi; bằng chứng kết quả hoàn mô phỏng chứng minh kết quả gắn hồ sơ và khoản thu nguồn. Nhầm hai nhóm làm hồ sơ đang chờ bị báo hoàn tất.
5. **Mã lịch, liên kết lượt cần thiết và bằng chứng hủy đúng lịch, đúng phiên bản.** Chi tiết phân bổ NB/BH và khoản hoàn không quyết định kết luận lịch, nên không mặc nhiên thuộc phạm vi xem của vai trò này trong ma trận học tập.
6. **Không.** Giữ chuỗi `v1 → v2` cùng căn cứ điều chỉnh do nguồn cung cấp và quyền đọc phù hợp. Bằng chứng thuộc lịch hoặc phí không thay thế căn cứ nguồn của kết quả và không cho phép xóa dấu vết.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi kết luận được đặt vào đúng một trong bốn chiều lịch, bằng chứng nguồn ngoài, phí và khoản hoàn mô phỏng; không dùng một cờ chung.
- [ ] Mã đối tượng, nguồn, phiên bản, mã bằng chứng và phạm vi liên kết đủ để không lấy kết luận A cho B hoặc lịch `102` cho lịch `101`.
- [ ] Điều chỉnh phí có căn cứ độc lập được cung cấp; bài không suy điều kiện hủy chỉ định hay điều kiện hoàn từ sự vắng mặt của kết quả.
- [ ] Tổng phí ròng bằng tổng phần NB và BH trong từng ca, với mức giảm của mỗi bên được đối chiếu riêng.
- [ ] Khoản thu được phân bổ đúng dòng; số thu ròng chỉ trừ khoản hoàn có bằng chứng kết quả, không trừ hồ sơ đang chờ.
- [ ] Mức giảm nghĩa vụ BH không bị ghi thành tiền đã thu hoặc đã hoàn khi dữ liệu thu BH bằng 0.
- [ ] Mọi ảnh chụp còn chênh lệch đều thể hiện số chênh và dữ kiện còn thiếu; không ép đối chiếu về 0 bằng một khoản tiền tự thêm.
- [ ] Bản tin nhận lặp được phân biệt với sự kiện mới bằng nguồn, danh tính, phiên bản và nội dung; có phép kiểm không cộng đôi.
- [ ] Bằng chứng cùng danh tính, phiên bản nhưng khác nội dung được hiển thị là mâu thuẫn, giữ dấu vết và không tự chọn bản đến sau.
- [ ] Lịch sử phí và chuỗi phiên bản kết quả còn truy vết; nhật ký truy cập không bị dùng thay bằng chứng kết quả khoản hoàn.
- [ ] Phạm vi đọc theo vai trò chỉ chứa dữ liệu hành chính tối thiểu; toàn bộ mã, số tiền, bằng chứng và tình huống đều giả lập, không có chỉ dẫn giao dịch hoặc chuyên môn y tế.

## 9. Tổng kết

Bốn loại kết luận trả lời bốn câu hỏi khác nhau:

- **Hủy lịch:** Kết luận hành chính nào đã có cho lịch hẹn cụ thể?
- **Bằng chứng hủy chỉ định:** Nguồn ngoài đã cung cấp bằng chứng nào cho đúng tham chiếu và phiên bản, ngoài phạm vi quyết định của bài?
- **Điều chỉnh phí:** Số tiền được tính và phần từng bên chịu thay đổi thế nào theo dữ kiện giả lập đã xác nhận?
- **Hoàn mô phỏng:** Có bằng chứng kết quả nào gắn với khoản thu mô phỏng, hay mới có hồ sơ chờ?

Phân tích đúng cần giữ nguyên ranh giới đối tượng, tách nghĩa vụ khỏi dòng tiền và giữ được chuỗi bằng chứng. Một nhãn “đã hủy” không đủ để thay thế các kết luận này.

## Tài liệu tham khảo

Các trang dưới được đối chiếu ở phiên bản cố định FHIR R4 v4.0.1 để tham khảo ranh giới dữ liệu. Các trạng thái tiếng Việt, ma trận quyền và quy tắc số học của ca là mô hình giáo dục do bài học đặt ra; không phải chính sách của HL7, quy tắc viện phí, quy định bảo hiểm hoặc căn cứ thực hiện giao dịch thật.

1. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html): tham khảo phân biệt lịch hẹn với lượt khám.
2. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): tham khảo ranh giới dữ liệu yêu cầu dịch vụ; không dùng để hướng dẫn quyết định chuyên môn.
3. [HL7 FHIR R4: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tham khảo dữ liệu phục vụ tính phí và phân biệt với giao dịch tiền.
4. [HL7 FHIR R4: Invoice](https://hl7.org/fhir/R4/invoice.html): tham khảo biểu diễn thông tin tính tiền, không phải chính sách hoàn tiền.
5. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký kiểm toán an ninh, không thay chứng cứ đối chiếu phí hoặc khoản hoàn mô phỏng.
