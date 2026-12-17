# Bảng giá theo cơ sở, nhóm dịch vụ và ngày hiệu lực

> **Trọng tâm bài học:** Xác định đúng dòng giá bằng cơ sở thực hiện, mã dịch vụ, đơn vị tính và mốc hiệu lực, rồi giữ được bằng chứng đã chọn giá nào cho từng yêu cầu. **Nguyên tắc cốt lõi:** Giá đã chốt phải truy nguyên được về phiên bản và quy tắc gốc; thay bảng giá, gộp hồ sơ hay sửa kết quả không tự viết lại khoản phí lịch sử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bảng giá, dòng phí đã chốt, phân bổ trách nhiệm và sự kiện ghi nhận thu trong cùng một lượt.
2. Chọn duy nhất một dòng giá theo cơ sở, dịch vụ, đơn vị, loại tiền và khoảng hiệu lực đầu đóng, cuối mở.
3. Thiết kế dữ liệu truy vết từ yêu cầu dịch vụ đến phiên bản giá, mốc chốt và mã sự kiện chống xử lý lặp.
4. Tính thành tiền và phần mỗi bên chịu theo quy tắc làm tròn giả lập, bảo đảm tổng phân bổ khớp từng dòng.
5. Kiểm chứng thiếu giá, trùng khoảng hiệu lực, sự kiện đến muộn và hủy dòng đã có ghi nhận thu mà không xóa lịch sử.
6. Đặc tả quyền soạn, duyệt, tra cứu và điều chỉnh giá, tách biệt với quyền truy cập hồ sơ hoặc kết quả.

## 1. Một dịch vụ không chỉ có một con số giá

Trong vận hành cơ sở y tế, câu hỏi cần trả lời không chỉ là “dịch vụ này giá bao nhiêu”, mà là:

> Tại cơ sở thực hiện này, dịch vụ và đơn vị tính này, ở mốc nghiệp vụ đã thống nhất, phiên bản bảng giá nào được áp dụng và con số nào đã được ghi nhận cho lượt dịch vụ cụ thể?

Bảng giá giúp nối danh mục dịch vụ với việc xác định số tiền của từng dòng dịch vụ. Nó không phải hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả hay sổ thu tiền. Nếu trộn các đối tượng đó, một thao tác đổi giá có thể vô tình làm thay đổi chi phí của lượt dịch vụ đã chốt trước đây.

Bài học tập trung vào cách phân tích phạm vi áp dụng, dữ liệu, phiên bản và dấu vết của bảng giá trong cơ sở y tế. Không nhắc lại quy trình BA tổng quát đã có trong BUSINESS_ANALYSIS.

**Phạm vi mô phỏng:** Tất cả cơ sở, mã dịch vụ, số tiền, tỷ lệ phân bổ và mốc năm 2030 bên dưới đều là dữ liệu học tập tự đặt. Đây không phải giá dịch vụ thực tế, quyền lợi bảo hiểm, quy định pháp luật, hướng dẫn thanh toán, chẩn đoán hay điều trị. Những lựa chọn về ngày chốt giá và làm tròn là chính sách giả lập của tình huống, không phải quy tắc áp dụng chung cho cơ sở y tế.

## 2. Phân biệt các đối tượng liên quan đến giá

| Đối tượng | Trả lời câu hỏi nào? | Quan hệ với bảng giá |
|---|---|---|
| Hồ sơ người bệnh | Đây là người nào, các định danh nào cùng chỉ về người đó? | Không tự quyết định giá và không phải khóa để gộp bảng giá |
| Lịch hẹn | Ai dự kiến đến đâu, vào khung giờ nào? | Có thể kèm báo giá dự kiến; không mặc nhiên phát sinh khoản phải thu |
| Lượt khám | Đợt tiếp nhận hoặc phục vụ nào đang diễn ra tại cơ sở? | Là ngữ cảnh để truy vết các yêu cầu dịch vụ, không thay thế phiên bản giá |
| Chỉ định/yêu cầu dịch vụ | Dịch vụ cụ thể nào được yêu cầu, số lượng và đơn vị tính nào? | Là đầu vào để tra giá theo chính sách đã công bố trong hệ thống |
| Kết quả | Đầu ra nào thuộc về yêu cầu dịch vụ và đang ở phiên bản nào? | Sửa kết quả không có nghĩa tự động đổi giá |
| Danh mục dịch vụ | Mã dịch vụ có nghĩa gì, thuộc nhóm nào, dùng đơn vị tính nào? | Cung cấp định danh và phạm vi phân loại cho dòng giá |
| Bảng giá | Dòng giá nào được phép áp dụng theo cơ sở và thời gian? | Là nguồn để tính giá ở thời điểm chốt |
| Dòng tính tiền đã chốt | Giao dịch này đã sử dụng giá và phiên bản nào? | Lưu bản chụp cần thiết; không tra lại giá hiện hành để viết lại lịch sử |
| Sổ chi tiết phát sinh | Các khoản tăng, giảm, phân bổ, đã ghi nhận thu và nghĩa vụ hoàn liên hệ thế nào? | Giữ chuỗi sự kiện tài chính nghiệp vụ, không phải danh mục giá |

Một mã dịch vụ có thể xuất hiện trong nhiều phiên bản bảng giá. Ngược lại, một kết quả có thể có nhiều phiên bản nhưng vẫn liên hệ với cùng một yêu cầu dịch vụ và dòng tính tiền ban đầu. Hai loại phiên bản đó phải độc lập.

## 3. Ba trục áp dụng: cơ sở, nhóm dịch vụ, thời gian

### 3.1. Cơ sở nào quyết định phạm vi giá?

Tình huống này sử dụng **cơ sở thực hiện dịch vụ** làm phạm vi tra giá. Cơ sở đặt lịch và cơ sở thu nhận yêu cầu có thể khác cơ sở thực hiện.

Ví dụ, lịch được đặt từ CS-A nhưng dịch vụ được xác nhận thực hiện tại CS-B. Hệ thống không được giữ giá CS-A chỉ vì đó là nơi tạo lịch, cũng không tự đổi giá sang CS-B sau khi khoản phí đã chốt mà không có quy trình xử lý thay đổi.

Cần xác định rõ:

- Mã cơ sở ổn định, không lấy tên hiển thị làm khóa.
- Cơ sở có thực sự cung cấp dịch vụ trong khoảng thời gian đó không. “Có giá” và “được cung cấp” là hai điều kiện riêng.
- Khi chuyển cơ sở trước khi chốt giá, cần tính lại và cho người có quyền xem chênh lệch.
- Khi chuyển cơ sở sau khi chốt giá, cần một sự kiện thay đổi có phê duyệt và liên kết với khoản cũ, không sửa ngầm cơ sở trên dòng đã ghi nhận.

Nếu hệ thống thật có giá dùng chung toàn chuỗi, đó phải là một cấp phạm vi được thiết kế rõ. Trong ví dụ bài này, **không có giá mặc định toàn chuỗi và không tự lấy giá của cơ sở khác khi thiếu giá**.

### 3.2. Nhóm dịch vụ tổ chức bảng giá, không thay mã dịch vụ

Nhóm dịch vụ giúp quản lý và duyệt một tập dòng giá liên quan. Nó không có nghĩa mọi dịch vụ trong nhóm đều có cùng giá.

Nhóm giả lập `G-HS` gồm:

| Mã dịch vụ | Tên giả lập | Đơn vị tính |
|---|---|---|
| DV-HS-01 | Trích xuất hồ sơ mô phỏng | yêu cầu |
| DV-HS-02 | Số hóa hồ sơ mô phỏng | đơn vị số hóa giả lập |

Một dòng giá luôn chỉ rõ mã dịch vụ và đơn vị tính. Không được lấy “giá trung bình của nhóm” để thay cho dòng giá bị thiếu.

Việc chuyển một dịch vụ sang nhóm khác cũng cần phiên bản hoặc dấu vết hiệu lực của phân loại. Dòng giao dịch cũ phải giữ nhóm/phân loại đã dùng lúc chốt, không đọc nhóm hiện tại rồi diễn giải lại lịch sử. Tối thiểu cần lưu phiên bản danh mục hoặc bản chụp mã nhóm và đơn vị tính tại thời điểm đó.

### 3.3. Ngày hiệu lực không phải ngày nhập dữ liệu

Bốn mốc cần tách riêng:

| Mốc | Ý nghĩa |
|---|---|
| `created_at` | Khi bản nháp được tạo |
| `published_at` | Khi phiên bản đã được duyệt và công bố trong hệ thống |
| `valid_from`, `valid_to` | Khoảng thời gian nghiệp vụ được phép áp dụng |
| `price_anchor_at` | Mốc nghiệp vụ của dòng dịch vụ dùng để chọn giá |

Ví dụ, ngày 25/07 đã công bố bảng giá có hiệu lực từ 01/08. Một dịch vụ chốt ngày 31/07 vẫn dùng giá tháng 7. Không được chọn bảng mới nhất theo ngày nhập hoặc theo số phiên bản lớn nhất.

Quy ước khoảng hiệu lực trong bài là **đầu đóng, cuối mở**:

```text
valid_from <= ngày tại cơ sở của price_anchor_at < valid_to
```

`[01/07/2030, 01/08/2030)` bao gồm ngày 31/07, không bao gồm ngày 01/08. Nhờ đó, hai phiên bản nối tiếp có thể dùng cùng một mốc chuyển tiếp mà không cùng hiệu lực tại mốc đó. Nếu có phiên bản không có ngày kết thúc, phải biểu diễn rõ là không giới hạn trên; phiên bản kế tiếp chỉ được công bố sau khi khoảng cũ đã được kết thúc theo luồng thay thế có lưu vết.

Hai cơ sở trong ví dụ cùng cấu hình múi giờ `UTC+07:00`. Với bảng giá theo ngày, hệ thống chuyển mốc sự kiện về ngày tại cơ sở trước khi so sánh. `31/07/2030 17:00 UTC` tương ứng `01/08/2030 00:00 UTC+07:00`, nên thuộc phiên bản bắt đầu từ 01/08. Trong triển khai có nhiều múi giờ, múi giờ cơ sở phải là cấu hình được quản lý, không lấy múi giờ trình duyệt của nhân viên.

## 4. Bộ dữ liệu bảng giá giả lập

Các bảng dưới chỉ dùng một loại tiền là VND. Mỗi số tiền đều là **giá giả lập của một đơn vị tính**, không phải giá thực tế hoặc tổng nghĩa vụ của người bệnh.

| Phiên bản bảng giá | Cơ sở | Nhóm | Khoảng hiệu lực | DV-HS-01 | DV-HS-02 |
|---|---|---|---|---:|---:|
| PL-A-HS-V1 | CS-A | G-HS | [01/07/2030, 01/08/2030) | 120.000 | 65.000 |
| PL-A-HS-V2 | CS-A | G-HS | [01/08/2030, 01/09/2030) | 125.000 | 67.500 |
| PL-B-HS-V1 | CS-B | G-HS | [01/07/2030, 01/09/2030) | 135.000 | 70.000 |

Cách đọc đúng:

- Cùng DV-HS-01, chốt tại CS-A ngày 31/07 được 120.000 VND/đơn vị.
- Cùng dịch vụ đó, chốt tại CS-A ngày 01/08 được 125.000 VND/đơn vị.
- Chốt tại CS-B ngày 01/08 được 135.000 VND/đơn vị.
- CS-C không có trong dữ liệu: trả trạng thái thiếu giá, không mặc định bằng 0 hoặc mượn giá CS-A.
- CS-A ngày 01/09 không thuộc V2. Nếu chưa có phiên bản mới, dừng chốt giá và đưa vào hàng đợi xử lý cấu hình.

Mỗi dòng giá còn cần mã dòng riêng, chẳng hạn `PE-A-V2-01` cho DV-HS-01 và `PE-A-V2-02` cho DV-HS-02. Chỉ lưu mã bảng giá là chưa đủ để truy ra đúng dịch vụ và đơn vị tính.

## 5. Mô hình dữ liệu tối thiểu để truy vết

### 5.1. Định nghĩa và phiên bản bảng giá

| Nhóm dữ liệu | Trường gợi ý | Ý nghĩa nghiệp vụ |
|---|---|---|
| Nhận diện | `price_list_id`, `version_id`, `version_no` | Phân biệt chuỗi bảng giá với từng phiên bản bất biến |
| Phạm vi | `facility_id`, `service_group_id`, `catalog_version_id` | Cơ sở, nhóm và phân loại làm cơ sở áp dụng |
| Thời gian | `valid_from`, `valid_to`, `facility_timezone` | Khoảng hiệu lực và cách diễn giải mốc thời gian |
| Tiền tệ | `currency`, `rounding_policy_id` | Loại tiền và quy tắc tính đã được duyệt |
| Kiểm soát | `state`, `approved_by`, `published_at`, `change_reason` | Ai duyệt, công bố khi nào và tại sao thay đổi |
| Liên kết | `supersedes_version_id` | Phiên bản thay thế cho phiên bản nào |

Mỗi dòng giá gồm `entry_id`, `service_id`, `billing_unit`, `unit_price` và, nếu được phép, giới hạn số lượng/độ chính xác số lượng theo quy ước dịch vụ. `unit_price` phải là số thập phân chính xác kèm loại tiền, không phải chuỗi “125k” hoặc số dấu phẩy động dùng để tính tiền.

Ví dụ biểu diễn dữ liệu học tập:

```json
{
  "version_id": "PL-A-HS-V2",
  "facility_id": "CS-A",
  "service_group_id": "G-HS",
  "catalog_version_id": "CAT-HS-2030-08",
  "currency": "VND",
  "valid_from": "2030-08-01",
  "valid_to": "2030-09-01",
  "facility_timezone": "UTC+07:00",
  "state": "PUBLISHED",
  "rounding_policy_id": "ROUND-DEMO-01",
  "entries": [
    {
      "entry_id": "PE-A-V2-01",
      "service_id": "DV-HS-01",
      "billing_unit": "yeu_cau",
      "unit_price": "125000"
    },
    {
      "entry_id": "PE-A-V2-02",
      "service_id": "DV-HS-02",
      "billing_unit": "don_vi_so_hoa_gia_lap",
      "unit_price": "67500"
    }
  ]
}
```

Các chuỗi số ở ví dụ dùng để giữ chính xác giá trị khi trao đổi dữ liệu; khi tính phải chuyển sang kiểu số thập phân chính xác theo hợp đồng dữ liệu. Không dùng phép cộng chuỗi.

### 5.2. Dòng tính tiền đã chốt

Dòng đã chốt nên giữ tối thiểu:

- Mã dòng, mã yêu cầu dịch vụ, mã lượt và cơ sở thực hiện.
- Mã hồ sơ gốc tại thời điểm ghi nhận và liên kết định danh hiện hành có kiểm soát.
- Mã dịch vụ, phiên bản danh mục, nhóm và đơn vị tính đã áp dụng.
- Mốc chốt giá, phiên bản bảng giá, mã dòng giá, đơn giá và loại tiền.
- Số lượng gốc, quy tắc làm tròn, giá trị trước làm tròn và thành tiền đã làm tròn.
- Phiên bản quy tắc phân bổ và phần trách nhiệm của từng bên.
- Người/hệ thống chốt, thời điểm ghi nhận, mã tương quan và mã sự kiện nguồn.

Lưu cả tham chiếu đến cấu hình lẫn bản chụp các yếu tố tính toán quan trọng giúp điều tra được “đã dùng quy tắc nào” và “đã dùng con số nào”. Không chỉ lưu tổng tiền cuối cùng.

## 6. Quy trình duyệt và công bố không làm mất lịch sử

Một luồng giả lập có thể đi theo chuỗi:

```mermaid
flowchart LR
    A[Soạn bản nháp] --> B[Kiểm tra phạm vi và khoảng hiệu lực]
    B --> C[So sánh chênh lệch với phiên bản trước]
    C --> D[Người có quyền phê duyệt]
    D --> E[Công bố phiên bản bất biến]
    E --> F[Được tra cứu khi mốc chốt thuộc khoảng hiệu lực]
    F --> G[Giữ lại để giải thích giao dịch lịch sử]
```

Trạng thái “đã công bố” không đồng nghĩa “đang có hiệu lực hôm nay”. Một bảng được công bố trước để dùng tháng sau vẫn chưa được áp dụng cho mốc của tháng này. Tương tự, phiên bản hết hiệu lực phải còn tra cứu được cho lịch sử.

Trước công bố, cần chặn:

1. Cơ sở hoặc dịch vụ không tồn tại trong phạm vi đã cấu hình.
2. Đơn vị tính của dòng giá không khớp đơn vị được phép của dịch vụ.
3. Giá thiếu loại tiền hoặc trộn nhiều loại tiền trong bảng được khai báo một loại tiền.
4. Ngày bắt đầu không nhỏ hơn ngày kết thúc.
5. Hai phiên bản có thể cùng khớp một dịch vụ tại một cơ sở, loại tiền và mốc chốt.
6. Thiếu dòng giá cho dịch vụ được tuyên bố đã được bao phủ bởi phiên bản mới.
7. Số lượng âm, đơn giá âm hoặc độ chính xác vượt chính sách của dữ liệu giả lập. Điều chỉnh giảm được ghi bằng nghiệp vụ điều chỉnh riêng, không nhập giá âm vào danh mục.

Với mô hình đơn giản trong bài, một dịch vụ chỉ có một nhóm tính giá hợp lệ tại một mốc. Nếu thực tế có nhiều danh sách cạnh tranh như giá theo thỏa thuận, chương trình hoặc đối tượng, cần mở rộng khóa và thứ tự ưu tiên một cách tường minh. Không tự thêm ưu tiên “giá thấp nhất” hoặc “bản mới nhất” để che lỗi trùng khớp.

**Quy tắc bất biến:** Không sửa trực tiếp đơn giá của phiên bản đã công bố. Thay đổi đi qua phiên bản mới. Nếu cần sửa sai ảnh hưởng đến giao dịch đã chốt, phải xác định tập giao dịch bị tác động và ghi điều chỉnh có phê duyệt, không để thay đổi danh mục tự viết lại các khoản cũ.

Việc kiểm tra và công bố phải kiểm soát cả trường hợp hai người cùng công bố. Hai bản nháp riêng lẻ có thể đều không trùng dữ liệu hiện tại nhưng lại trùng nhau nếu được công bố gần như đồng thời. Kết quả cuối cùng vẫn phải bảo đảm không có hai giá cùng khớp.

## 7. Chốt giá cho một yêu cầu dịch vụ

### 7.1. Chọn một mốc nghiệp vụ có thể giải thích

Trong tình huống học tập, **giá được chốt tại thời điểm cơ sở thực hiện xác nhận yêu cầu dịch vụ**. Lịch hẹn chỉ mang thông tin dự kiến. Đây là lựa chọn giả lập nhằm làm rõ cách phân tích, không áp đặt quy trình của cơ sở thật.

Ví dụ:

- 30/07: tạo lịch hẹn cho 02/08, hiển thị báo giá dự kiến kèm phiên bản và điều kiện.
- 02/08: CS-A xác nhận yêu cầu dịch vụ, chốt theo V2.
- 03/08: nhận kết quả nghiệp vụ, không chạy lại tra giá theo ngày trả kết quả.

Nếu cơ sở có chính sách giữ giá báo trước, cần có đối tượng cam kết giá riêng với hạn dùng và điều kiện sử dụng. Không thể xem mọi báo giá hiển thị trên lịch hẹn là cam kết như vậy.

### 7.2. Thuật toán nghiệp vụ

```text
Đầu vào: cơ sở thực hiện, mã dịch vụ, đơn vị, số lượng,
          loại tiền, thời điểm chốt, mã sự kiện xác nhận.

1. Kiểm tra sự kiện đã được xử lý chưa để chống ghi nhận lặp.
2. Xác minh ngữ cảnh dịch vụ và chuyển mốc chốt về ngày tại cơ sở.
3. Tìm phiên bản đã công bố đúng cơ sở, phân loại và khoảng hiệu lực.
4. Tìm dòng giá đúng dịch vụ, đơn vị và loại tiền.
5. Không tìm thấy: báo MISSING_PRICE, không chốt tiền.
6. Tìm thấy hơn một giá hợp lệ: báo AMBIGUOUS_PRICE, không tự chọn.
7. Tìm thấy đúng một giá: tính bằng số thập phân chính xác và làm tròn.
8. Lưu tham chiếu phiên bản và bản chụp giá trên dòng giao dịch.
9. Ghi nhận sự kiện thành công để lần gửi lại trả cùng kết quả,
   không tạo thêm khoản phí.
```

Tra đúng giá và ghi dòng giao dịch phải tạo thành một kết quả nhất quán. Nếu dịch vụ chưa ghi nhận được mà giao diện đã hiển thị “đã chốt”, hoặc dòng đã ghi nhưng dấu chống lặp chưa ghi, việc gửi lại có thể tạo phí trùng.

Khi sự kiện đến muộn, `received_at` không được tự thay `price_anchor_at`. Ví dụ, yêu cầu được xác nhận 31/07 nhưng sự kiện đến hệ thống ngày 01/08 cần dùng mốc nghiệp vụ đã được xác thực theo chính sách, đồng thời ghi cả hai thời điểm. Nhập lùi ngày thủ công hoặc sửa mốc chốt phải có quyền, lý do và dấu vết; không dùng chức năng này để tùy chọn giá có lợi.

## 8. Tiền tệ, số lượng và làm tròn

Quy tắc mô phỏng `ROUND-DEMO-01` quy định:

- Tính trên số thập phân chính xác.
- Loại tiền của ca là VND; ca học tập chọn mức ghi nhận thành tiền là số nguyên VND.
- DV-HS-01 chỉ dùng số lượng nguyên theo đơn vị “yêu cầu”.
- DV-HS-02 cho phép tối đa ba chữ số thập phân theo đơn vị giả lập của nó.
- Mỗi dòng lấy `số lượng × đơn giá`, sau đó làm tròn `HALF_UP` đến số nguyên; với số dương trong ca này, phần lẻ từ 0,5 làm tròn lên.
- Tổng lượt bằng tổng các dòng đã làm tròn, không tính lại từ một phép nhân hoặc tổng chưa làm tròn khác.
- Khoản đảo toàn bộ một dòng lấy đúng số đối của thành tiền đã ghi, không tính lại bằng đơn giá hiện hành.

Đây là quy ước nội bộ của bài, không khẳng định một quy tắc tiền tệ hoặc quy định thu phí thực tế.

Ví dụ CS-A ngày 02/08:

| Dòng | Dịch vụ | Số lượng | Đơn giá giả lập | Trước làm tròn | Thành tiền |
|---|---|---:|---:|---:|---:|
| L1 | DV-HS-01 | 1 | 125.000 | 125.000 | 125.000 |
| L2 | DV-HS-02 | 1,333 | 67.500 | 89.977,5 | 89.978 |
| Tổng | | | | | **214.978 VND** |

Không suy ra rằng có thể nhập số lượng lẻ cho mọi dịch vụ. Nếu L1 nhận số lượng 1,333, lỗi nằm ở đơn vị và quy tắc số lượng, không phải chỉ ở cách làm tròn.

Nếu có nhiều loại tiền, không cộng trực tiếp các số tiền khác loại. Bài này không có chuyển đổi ngoại tệ. Nếu triển khai cần chuyển đổi thì nguồn tỷ giá, mốc tỷ giá, chiều đổi và quy tắc làm tròn phải là chính sách riêng có phiên bản.

## 9. Đơn giá khác với phần mỗi bên chịu

Bảng giá xác định giá trị dòng dịch vụ. Phần người bệnh và bên chi trả chịu còn phụ thuộc quy tắc phân bổ, phạm vi chấp nhận và các sự kiện đối soát. Không được đồng nhất “có giá” với “được bảo hiểm chấp nhận”.

Để kiểm tra số học, ca giả lập quy định: người bệnh chịu 40% **trên từng dòng đã làm tròn**, làm tròn phần này đến số nguyên theo cùng phương pháp; bên chi trả giả lập chịu phần còn lại của dòng. Tỷ lệ này hoàn toàn tự đặt, không mô tả quyền lợi thực tế. Chưa có tranh chấp hoặc khoản không được chấp nhận trong ca.

| Dòng | Thành tiền | Người bệnh | Bên chi trả giả lập |
|---|---:|---:|---:|
| L1 | 125.000 | 50.000 | 75.000 |
| L2 | 89.978 | 35.991 | 53.987 |
| Tổng | **214.978** | **85.991** | **128.987** |

Với L2: `89.978 × 40% = 35.991,2`, làm tròn thành 35.991. Phần bên chi trả được xác định bằng `89.978 − 35.991 = 53.987`, nhờ đó tổng trách nhiệm luôn khớp thành tiền. Không làm tròn độc lập cả hai bên rồi bỏ qua chênh lệch.

Cần phân biệt ba đại lượng:

- **Trách nhiệm đã phân bổ:** bên nào được ghi nhận phải chịu bao nhiêu theo phiên bản quy tắc của ca.
- **Số đã ghi nhận thu:** đã có sự kiện thu được xác nhận hay chưa, liên kết với khoản nào.
- **Còn phải thu hoặc nghĩa vụ hoàn:** phần chênh giữa nghĩa vụ hiện tại và các sự kiện đã ghi nhận, không phải giá danh mục mới.

Thông tin dự kiến do bảng giá trả về không tự trở thành xác nhận chi trả. Nếu bên chi trả chỉ chấp nhận một phần, lưu số đề nghị và số được chấp nhận riêng; thay đổi trách nhiệm qua sự kiện điều chỉnh theo thẩm quyền, không đổi đơn giá gốc để ép tổng cho khớp.

## 10. Sản phẩm mẫu: thay giá, chốt phí và hủy dòng đã có ghi nhận thu

### 10.1. Ngữ cảnh và các định danh riêng biệt

Dữ liệu hoàn toàn giả lập:

- Hồ sơ `P-DEMO-01`.
- Lịch hẹn `AP-DEMO-01`, được tạo 30/07 cho ngày 02/08.
- Lượt `ENC-DEMO-01`, được tiếp nhận tại CS-A ngày 02/08.
- Hai yêu cầu `REQ-DEMO-01` và `REQ-DEMO-02`, tương ứng L1 và L2 ở trên.
- Mốc xác nhận yêu cầu đều thuộc ngày 02/08 theo múi giờ cơ sở.
- Các dòng phí sử dụng `PL-A-HS-V2`, không dùng bảng tháng 7 gắn với ngày tạo lịch.

Hai yêu cầu có mã khác nhau dù cùng một lượt và cùng nhóm dịch vụ. Sự kiện xác nhận gửi lại với cùng mã sự kiện chỉ được trả lại dòng phí cũ.

### 10.2. Sổ chi tiết phát sinh ban đầu

Sổ dưới là sổ chi tiết nghiệp vụ giản lược, **không phải mẫu định khoản kế toán đầy đủ**.

| Sự kiện | Dòng gốc | Giá trị dịch vụ tăng/giảm | Trách nhiệm người bệnh tăng/giảm | Trách nhiệm bên chi trả tăng/giảm |
|---|---|---:|---:|---:|
| POST-L1 | L1 | +125.000 | +50.000 | +75.000 |
| POST-L2 | L2 | +89.978 | +35.991 | +53.987 |
| Cộng | | **214.978** | **85.991** | **128.987** |

Giả sử hệ thống thu riêng đã có một sự kiện xác nhận nhận 85.991 VND từ người bệnh; chưa có ghi nhận nhận tiền của bên chi trả. Bài này chỉ tiếp nhận dữ kiện sự kiện đó, không hướng dẫn thực hiện thanh toán.

### 10.3. Hủy L2 sau khi đã có ghi nhận thu

REQ-DEMO-02 được hủy hợp lệ theo quy trình vận hành giả lập, trước khi tạo đầu ra. Người có quyền đã phê duyệt điều chỉnh toàn bộ L2. Không xóa L2 khỏi lịch sử và không lấy giá ở thời điểm hủy để tính lại.

Ghi thêm sự kiện `REV-L2` tham chiếu `POST-L2`:

| Sự kiện | Giá trị dịch vụ | Người bệnh | Bên chi trả |
|---|---:|---:|---:|
| REV-L2 | −89.978 | −35.991 | −53.987 |
| Tổng sau điều chỉnh | **125.000** | **50.000** | **75.000** |

Kết quả đối chiếu:

- Giá trị dịch vụ còn hiệu lực: 125.000 VND.
- Người bệnh còn trách nhiệm 50.000 VND nhưng đã có ghi nhận thu 85.991 VND, phát sinh nghĩa vụ hoàn giả lập 35.991 VND.
- Bên chi trả chưa có ghi nhận thu và còn trách nhiệm 75.000 VND.
- Việc ghi nhận nghĩa vụ hoàn **không đồng nghĩa tiền đã được hoàn**. Chỉ một sự kiện hoàn được hệ thống liên quan xác nhận mới làm thay đổi trạng thái đó.

Nếu có sự kiện hoàn xác nhận đủ 35.991 VND thì số tiền ròng đã ghi nhận từ người bệnh còn 50.000 VND. Đây là phép đối chiếu trạng thái, không phải hướng dẫn khởi tạo, phê duyệt hoặc chuyển tiền hoàn.

Khi yêu cầu hủy được gửi lại, mã sự kiện và liên kết đảo phải ngăn việc giảm thêm 89.978 VND lần nữa. Với hủy một phần, cần quy tắc phân bổ số lượng và số tiền riêng; không áp dụng công thức đảo toàn bộ một cách máy móc.

### 10.4. Bộ tiêu chí nghiệm thu cho sản phẩm mẫu

Sản phẩm đầu ra của ca gồm hai dòng phí có bản chụp giá, chuỗi `POST-L1`, `POST-L2`, `REV-L2`, bảng đối chiếu trách nhiệm/ghi nhận thu/nghĩa vụ hoàn ở trên và các tiêu chí kiểm thử dưới đây. Toàn bộ chỉ là đặc tả dữ liệu mô phỏng; không thực hiện giao dịch hay tạo lệnh thu, hoàn thật.

| Mã | Given: dữ kiện | When: sự kiện | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | AP-DEMO-01 tạo 30/07, yêu cầu tại CS-A có mốc xác nhận 02/08/2030 | Chốt L1 và L2 | Cả hai dùng PL-A-HS-V2; L1 tham chiếu PE-A-V2-01, L2 tham chiếu PE-A-V2-02; lưu mốc chốt, mã yêu cầu và mã sự kiện nguồn |
| AC-02 | L1 có số lượng 1; L2 có số lượng 1,333 đúng đơn vị cho phép | Áp dụng ROUND-DEMO-01 và phân bổ giả lập 40% từng dòng | Tổng 214.978; người bệnh 85.991; bên chi trả 128.987; tổng hai bên khớp từng dòng |
| AC-03 | POST-L2 tồn tại; sự kiện xác nhận gốc đã xử lý thành công | Nhận lại chính sự kiện đó | Trả lại L2 cũ, không thêm dòng phí hoặc tăng tổng trách nhiệm |
| AC-04 | Có phê duyệt giả lập hợp lệ cho hủy toàn bộ REQ-DEMO-02; đã ghi nhận thu người bệnh 85.991 | Ghi nhận một lần REV-L2 | Giữ POST-L2; lưu liên kết đảo, lý do và người duyệt; trách nhiệm còn 50.000 và 75.000; nghĩa vụ hoàn người bệnh 35.991 nhưng chưa đánh dấu đã hoàn |
| AC-05 | REV-L2 đã có hiệu lực | Nhận lại sự kiện hủy cho cùng khoản gốc | Không đảo lần hai; tổng giá trị còn 125.000 và chuỗi lịch sử không thay đổi |
| AC-06 | Một yêu cầu thử riêng tại CS-C không có giá, hoặc cấu hình thử tại CS-A có hai giá cùng khớp | Thực hiện tra giá trong bộ kiểm thử | Trả MISSING_PRICE hoặc AMBIGUOUS_PRICE tương ứng; không ghi khoản phí, không mượn giá hay chọn bản mới nhất |
| AC-07 | L1 đã chốt; hồ sơ được gộp có phê duyệt hoặc RES-DEMO-01 được sửa V1 thành V2 | Xem lại dòng phí theo quyền | L1 vẫn 125.000, giữ hồ sơ nguồn và liên kết yêu cầu/kết quả; không tự sinh phí mới, không cấp thêm quyền xem dữ liệu do gộp |

**Bốn điểm phân tích thiết kế:**

1. **Tách báo giá khỏi chốt giá:** AP-DEMO-01 chỉ là dự kiến, còn mốc xác nhận yêu cầu quyết định phiên bản. Nhờ đó việc tạo lịch trước ngày đổi giá không âm thầm trở thành cam kết giữ giá.
2. **Giữ tham chiếu và bản chụp:** Mã phiên bản/dòng giá cho biết nguồn cấu hình; đơn giá, số lượng, quy tắc làm tròn và phân bổ đã lưu giúp tái tính đúng lịch sử ngay cả khi danh mục hiện tại thay đổi.
3. **Tách điều chỉnh nghĩa vụ khỏi dòng tiền:** REV-L2 giảm trách nhiệm theo đúng dòng gốc, không phải bằng chứng tiền đã hoàn. Cách tách này giải thích được vì sao nghĩa vụ hoàn có thể tồn tại khi chưa có sự kiện hoàn xác nhận.
4. **Kiểm soát cả tính duy nhất và quyền:** Mỗi sự kiện chỉ có một tác động; mỗi phê duyệt phải truy được người có quyền và phạm vi. Mã chống lặp không thay cho kiểm tra quyền, cũng không ngăn hai yêu cầu hợp lệ khác nhau.

**Nhánh biên về thời điểm:** Với một yêu cầu thử riêng tại CS-A có mốc xác nhận `31/07/2030 17:00 UTC`, ngày tại cơ sở là 01/08 nên chọn V2. Nếu bằng chứng nguồn cho mốc xác nhận không đáng tin hoặc người nhập không có quyền sửa mốc, dừng chốt để xác minh; không đổi sang ngày nhận hoặc chọn V1 để tiếp tục cho xong.

## 11. Những thay đổi khác không được làm sai giá lịch sử

### 11.1. Đặt trùng lịch

Nếu nhân viên tạo hai lịch hẹn trùng khung giờ cho cùng người bệnh, đây là vấn đề lịch hẹn cần kiểm tra. Hai lịch không tự tương đương hai dịch vụ có phí. Chống trùng lịch dựa vào quy tắc lịch; chống ghi phí lặp dựa vào yêu cầu dịch vụ và mã sự kiện đã xử lý.

Không chặn mọi dòng cùng mã dịch vụ trong cùng ngày, vì người bệnh có thể có hai yêu cầu hợp lệ riêng biệt. Hệ thống cần phân biệt “hai dịch vụ thật” với “một sự kiện được gửi lại”.

### 11.2. Gộp hồ sơ trùng

Giả sử phát hiện `P-DEMO-01` và `P-DEMO-02` cùng chỉ một người trong dữ liệu mô phỏng. Việc gộp phải có người có quyền duyệt, căn cứ đối chiếu và nhật ký trước khi thực hiện.

Sau gộp, giao diện có thể tổng hợp các khoản dưới hồ sơ hợp nhất. Tuy nhiên phải còn truy được hồ sơ nguồn của từng dòng, yêu cầu dịch vụ gốc, giá chốt và các sự kiện điều chỉnh. Không cộng lại hai khoản chỉ vì hệ thống nhận được lại thông tin hồ sơ, cũng không tự xóa một khoản vì hai dòng có cùng số tiền.

Cần đánh giá phí trùng bằng chứng cứ nghiệp vụ của yêu cầu và sự kiện, không chỉ bằng việc hai hồ sơ đã được gộp.

### 11.3. Điều chỉnh kết quả có phiên bản

Đầu ra `RES-DEMO-01/V1` của REQ-DEMO-01 được thay bởi `RES-DEMO-01/V2` do sửa thông tin hành chính giả lập. V2 giữ liên kết với V1, lý do, người duyệt và mốc công bố. Người được phép chỉ xem phiên bản và nội dung thuộc quyền của mình.

Giá của L1 vẫn là 125.000 VND từ PL-A-HS-V2. Không tra lại giá theo ngày sửa kết quả và không tự tạo một dòng phí mới. Nếu có yêu cầu điều chỉnh phí vì một sự kiện vận hành riêng, đó là hồ sơ điều chỉnh độc lập, phải chỉ rõ căn cứ và người phê duyệt. Bài này không đánh giá nội dung chuyên môn hoặc đưa ra quyết định lâm sàng.

## 12. Quyền truy cập và dấu vết cần giữ

| Vai trò giả lập | Được làm | Không tự được làm |
|---|---|---|
| Quản trị danh mục | Soạn phiên bản giá, kiểm tra mã và đơn vị | Công bố bản do mình soạn nếu chính sách tách vai trò yêu cầu người duyệt khác |
| Người phê duyệt giá | Xem chênh lệch, duyệt phạm vi và hiệu lực | Sửa ngầm giao dịch lịch sử đã chốt |
| Nhân viên tiếp nhận | Xem giá dự kiến hoặc giá đã chốt cần cho công việc | Sửa đơn giá, nhập lùi mốc chốt hoặc xem toàn bộ kết quả không cần thiết |
| Nhân viên đối soát | Xem dòng phí, phân bổ và chuỗi điều chỉnh được phân quyền | Đổi trách nhiệm hoặc đánh dấu đã hoàn chỉ bằng sửa một ô tổng tiền |
| Bên chi trả giả lập | Xem phần dữ liệu được cấp quyền liên quan đến trách nhiệm của mình | Xem mọi hồ sơ, kết quả hoặc thỏa thuận giá ngoài phạm vi |
| Người bệnh | Xem giá và khoản liên quan đến mình qua kênh được phép | Xem dữ liệu hồ sơ khác hoặc nhật ký nội bộ không thuộc phạm vi được cấp |

Quyền xem bảng giá không kéo theo quyền xem hồ sơ hay kết quả. Với bảng giá công khai, quyền xem có thể rộng; với dữ liệu phân bổ, giao dịch và bảng giá thỏa thuận, phạm vi cần hẹp hơn. Trong mọi trường hợp, kết quả tra giá chỉ cần trả dữ liệu cần thiết cho công việc, không kèm toàn bộ hồ sơ.

Nhật ký phải phân biệt:

- Thay đổi cấu hình: ai tạo, duyệt, công bố hoặc thu hồi khả năng dùng cho giao dịch mới.
- Quyết định tính giá: đầu vào nào khớp phiên bản và dòng giá nào.
- Ngoại lệ: thiếu giá, nhiều giá cùng khớp, sai đơn vị, sửa mốc sự kiện.
- Điều chỉnh: khoản gốc, lý do, người duyệt, số tiền tăng giảm và mã chống xử lý lặp.

Thu hồi một phiên bản khỏi việc chọn cho giao dịch mới không được làm mất khả năng giải thích giao dịch cũ. Các quyền sửa cấu hình và phê duyệt điều chỉnh nên được tách theo thiết kế kiểm soát của tổ chức.

## 13. Các tình huống biên cần đưa vào đặc tả

| Tình huống | Kết quả mong đợi trong mô hình bài học |
|---|---|
| Mốc chốt đúng 00:00 ngày 01/08 tại CS-A | Chọn V2, không đồng thời chọn V1 |
| Tạo lịch tháng 7 nhưng xác nhận dịch vụ tháng 8 | Dùng mốc xác nhận; báo giá dự kiến không tự khóa giá |
| Gửi lại sự kiện xác nhận cùng mã | Trả cùng dòng phí, không phát sinh thêm |
| Hai yêu cầu hợp lệ khác mã cho cùng dịch vụ | Đánh giá từng yêu cầu; không chặn chỉ vì trùng người và ngày |
| Hai phiên bản cùng khớp | Chặn công bố hoặc chặn chốt nếu lỗi đã lọt qua; không chọn ngẫu nhiên |
| Thiếu giá cơ sở thực hiện | Báo thiếu giá và chuyển xử lý cấu hình, không mượn giá cơ sở khác |
| Thiếu dòng giá nhưng có tên nhóm | Không dùng một con số đại diện của nhóm |
| Thay đơn vị tính trong danh mục | Có phiên bản/ánh xạ được duyệt; không giữ số lượng cũ với ý nghĩa mới |
| Công bố bảng mới khi dịch vụ đã chốt | Dòng cũ giữ giá và quy tắc cũ |
| Hủy toàn bộ dòng đã chốt | Ghi số đối của dòng gốc và phân bổ gốc; không xóa lịch sử |
| Nhận hai lần sự kiện hủy | Chỉ một lần điều chỉnh có hiệu lực |
| Gộp hồ sơ sau chốt phí | Giữ nguồn gốc và tham chiếu; không tự cộng hoặc xóa phí |
| Sửa kết quả V1 thành V2 | Giữ chuỗi kết quả; không tự định giá lại |
| Đổi cơ sở sau chốt | Có luồng xử lý thay đổi riêng và dấu vết, không sửa âm thầm khóa tra giá |
| Nhận sự kiện muộn qua ngày đổi giá | Dùng mốc nghiệp vụ được xác thực, lưu cả thời điểm nhận |

Không sử dụng giá 0 để thay cho lỗi thiếu giá. Dịch vụ miễn phí, nếu mô hình có, cần một dòng giá 0 đã được phê duyệt với phạm vi và lý do rõ ràng; đây là trạng thái hợp lệ khác hẳn không tìm thấy giá.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn PL-A-HS-V2 cho mọi yêu cầu vì đây là bản có số phiên bản lớn nhất | Nhầm thứ tự phiên bản với phạm vi hiệu lực, làm sai yêu cầu chốt 31/07 | Sai: lấy bản mới nhất. Đúng: lọc đủ cơ sở, dịch vụ, đơn vị, tiền và ngày tại cơ sở của mốc chốt; 31/07 tại CS-A vẫn thuộc V1 |
| Thiếu giá CS-C thì lấy CS-A hoặc ghi giá 0 | Dùng giá trị mặc định để che thiếu cấu hình, gây khoản phí không có căn cứ | Trả MISSING_PRICE và không ghi phí; chỉ nhận giá 0 khi tồn tại dòng giá 0 đã được duyệt đúng phạm vi |
| Hai bản cùng khớp nhưng hệ thống chọn bản rẻ hơn | Không kiểm soát khoảng chồng lấn; cùng đầu vào có thể cho kết quả khác nhau | Chặn công bố trùng, kiểm tra lại tại lúc chọn giá; trả AMBIGUOUS_PRICE nếu lỗi lọt qua, không tự thêm ưu tiên |
| Sau đổi giá hoặc hủy L2, tính lại dòng cũ theo bảng hiện hành | Thiếu bản chụp và liên kết đảo, làm mất khả năng đối chiếu trách nhiệm cũ | Giữ PL-A-HS-V2 và thành tiền gốc; REV-L2 lấy đúng −89.978, −35.991 và −53.987, kèm phê duyệt giả lập |
| Tính tổng từ số chưa làm tròn hoặc làm tròn độc lập cả hai bên chịu | Dùng nhiều cơ sở tính khác nhau khiến tổng dòng và phân bổ lệch nhau | Chốt L2 là 89.978 trước; người bệnh 35.991; phần còn lại 53.987; tổng lượt bằng tổng các dòng đã làm tròn |
| Nhận lại xác nhận/hủy là ghi thêm tác động, hoặc chặn mọi dịch vụ cùng người cùng ngày | Nhầm lặp truyền tin với hai yêu cầu có thật, gây phí trùng hoặc chặn sai | Dùng mã sự kiện nguồn và liên kết khoản gốc trong một kết quả nhất quán; hai yêu cầu khác mã vẫn được kiểm tra độc lập |
| Vừa phát sinh nghĩa vụ hoàn đã hiển thị “đã hoàn” | Gộp trách nhiệm và trạng thái dòng tiền; người đối soát tưởng nghĩa vụ đã xử lý | Giữ trạng thái chưa có xác nhận hoàn; chỉ cập nhật khi có sự kiện xác nhận từ hệ thống liên quan, không khởi tạo chuyển tiền trong bài |
| Cho người xem bảng giá xem luôn hồ sơ/kết quả đầy đủ | Nhầm quyền cấu hình công khai với quyền dữ liệu người bệnh, gây lộ thông tin | Tách quyền theo đối tượng và phạm vi; chỉ trả các trường cần cho tra giá/đối soát, kiểm thử từ chối truy cập ngoài quyền |

## Bài thực hành

Dùng nguyên bảng giá, múi giờ và chính sách giả lập ở trên, không tra giá thực tế. Năm của các mốc rút gọn là 2030. Mỗi bài là một ca kiểm thử độc lập, không cộng các phát sinh giữa các bài.

1. **Chọn giá cơ bản:** REQ-EX-01 yêu cầu 1 DV-HS-01, đơn vị “yêu cầu”, VND, được xác nhận tại CS-B lúc 09:00 ngày 01/08/2030. Hãy xuất một dòng kết quả gồm phiên bản, đơn giá, thành tiền và ba dữ kiện truy vết bổ sung.
2. **Sự kiện đến muộn:** REQ-EX-02 yêu cầu 1 DV-HS-02 đúng đơn vị tại CS-A; mốc xác nhận nguồn là 31/07/2030 23:55 UTC+07:00 nhưng hệ thống nhận vào 01/08/2030 00:05 cùng múi giờ. Hãy xuất phiên bản/đơn giá cần dùng, ít nhất ba điều kiện xác thực mốc gốc và kết quả xử lý nếu không xác thực được. Giải thích vì sao ngày nhận không đủ quyết định giá.
3. **Chồng lấn hiệu lực:** Một bản nháp mới cho CS-A được khai báo `[15/08, 15/09)` cho cùng dịch vụ, đơn vị và tiền; PL-A-HS-V2 vẫn giữ `[01/08, 01/09)`. Hãy xuất khoảng trùng và một phương án công bố hợp lệ không sửa dòng giao dịch cũ, kèm liên kết thay thế, lý do, người duyệt giả lập và một phép kiểm tại ranh giới.
4. **Đối chiếu điều chỉnh:** Trong ca độc lập EX-04, X1 và X2 có cùng số lượng, đơn giá và phân bổ như L1, L2: POST-X1 là 125.000 = 50.000 + 75.000; POST-X2 là 89.978 = 35.991 + 53.987. Người bệnh đã có ghi nhận thu 85.991; bên chi trả chưa có ghi nhận thu. Hủy toàn bộ X2 đã được người có quyền giả lập phê duyệt; chưa có sự kiện hoàn. Hãy lập bảng tăng giảm và đối chiếu riêng giá trị dịch vụ, phần mỗi bên chịu, số đã ghi nhận thu, nghĩa vụ hoàn, kết quả nhận lại sự kiện hủy. Nêu dữ kiện còn thiếu trước khi kết luận “đã hoàn”.
5. **Tổng hợp truy vết:** Trong ca độc lập EX-05, dòng Z1 của REQ-EX-05 thuộc ENC-EX-05 dùng PL-A-HS-V2/PE-A-V2-01, số lượng 1, giá 125.000; mốc chốt 02/08/2030 tại CS-A. Hồ sơ P-EX-A được gộp vào P-EX-B sau phê duyệt; kết quả RES-EX-05/V1 được thay bằng V2 do sửa hành chính có duyệt. Hãy xuất sơ đồ hoặc danh sách các liên kết phải còn nguyên, ba tiêu chí nghiệm thu và một kiểm thử quyền ngoài phạm vi để giải thích vì sao Z1 vẫn dùng giá 125.000.

Mục đích là giải thích được nguồn gốc của con số và trạng thái nghiệp vụ, không chỉ tính ra một tổng tiền.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **EX-01:** Chọn PL-B-HS-V1, đơn giá 135.000 VND/yêu cầu, thành tiền 135.000 VND. Ba dữ kiện bổ sung có thể là REQ-EX-01/mã sự kiện nguồn, mốc chốt đầy đủ múi giờ, mã dòng giá thực tế đã chọn trong PL-B-HS-V1. Phải lấy mã dòng từ cấu hình, không tự bịa vì bài chưa cấp mã cụ thể cho CS-B. Bản ghi đầy đủ vẫn cần cơ sở, đơn vị, số lượng, quy tắc làm tròn và các trường ở mục 5.2; chọn bản này vì 01/08 thuộc khoảng hiệu lực của CS-B, không phải vì giá cao hay thấp.
2. **EX-02:** Chọn PL-A-HS-V1, đơn giá 65.000 VND/đơn vị khi mốc gốc được xác thực. Cần đối chiếu nguồn và mã sự kiện xác nhận đúng REQ-EX-02; kiểm tra múi giờ/cơ sở thực hiện; xác nhận mốc không bị sửa trái quyền, đồng thời lưu thời điểm nhận riêng và kiểm tra chống lặp. Nếu không đủ bằng chứng thì chuyển trạng thái chờ xác minh, không chốt phí. Ngày nhận 01/08 chỉ mô tả việc truyền tin, không thay sự kiện xác nhận 31/07 theo chính sách giả lập.
3. **EX-03:** Khoảng trùng là `[15/08, 01/09)`, nên bản nháp ban đầu không được công bố. Một phương án là trình duyệt lại bản mới PL-A-HS-V3 dùng `[01/09, 15/09)`, `supersedes_version_id = PL-A-HS-V2`, lưu bản nháp bị từ chối và lý do lùi mốc để tránh trùng; người duyệt giả lập APPR-EX-03 tách khỏi người soạn xác nhận phạm vi. Giữ V2 và mọi dòng đã chốt. Phép kiểm: 31/08 chọn V2, đúng 00:00 ngày 01/09 chọn V3 nếu đã công bố, 15/09 không thuộc V3. Đơn giá V3 chưa được đề cho nên chưa kết luận số tiền; việc thay ngày cần được phê duyệt lại, không tự đổi ngày của bản đã công bố.
4. **EX-04:** Bảng sau dùng VND, dấu âm là điều chỉnh nghiệp vụ giả lập:

   | Sự kiện | Giá trị dịch vụ | Người bệnh | Bên chi trả |
   |---|---:|---:|---:|
   | POST-X1 | +125.000 | +50.000 | +75.000 |
   | POST-X2 | +89.978 | +35.991 | +53.987 |
   | REV-X2, tham chiếu POST-X2 và phê duyệt giả lập | −89.978 | −35.991 | −53.987 |
   | Còn hiệu lực | **125.000** | **50.000** | **75.000** |

   Người bệnh đã ghi nhận thu 85.991, nghĩa vụ còn 50.000 nên phát sinh nghĩa vụ hoàn 35.991; bên chi trả đã ghi nhận thu 0 và còn phải thu 75.000. Nhận lại sự kiện hủy không có tác động thêm. Chưa thể nói đã hoàn vì thiếu sự kiện hoàn được xác nhận, số tiền và tham chiếu tới nghĩa vụ tương ứng. Nếu sau đó có xác nhận hoàn đủ 35.991 thì số ròng đã ghi nhận từ người bệnh là 50.000, không phải thay đổi thêm trách nhiệm dịch vụ. Không khởi tạo giao dịch thật để trả lời bài.
5. **EX-05:** Chuỗi tối thiểu: `P-EX-A → hồ sơ phê duyệt gộp → P-EX-B`; Z1 giữ hồ sơ nguồn P-EX-A, REQ-EX-05 và ENC-EX-05. Từ Z1 truy PL-A-HS-V2/PE-A-V2-01, cơ sở CS-A, ngày chốt, đơn vị/số lượng, đơn giá, quy tắc làm tròn/phân bổ và mã sự kiện. REQ-EX-05 truy RES-EX-05/V1 và V2 với liên kết thay thế, lý do và phê duyệt hành chính. Ba tiêu chí: (a) sau gộp vẫn giải thích được nguồn Z1; (b) sau sửa kết quả Z1 vẫn 125.000, không thêm phí; (c) gửi lại sự kiện gộp/sửa không tạo dòng mới và chuỗi phiên bản còn nguyên. Kiểm thử quyền: vai trò chỉ tra giá không được đọc nội dung RES-EX-05 hay toàn bộ hồ sơ P-EX-B; gộp định danh không phải cấp quyền mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bảng đã công bố chưa chắc áp dụng cho mốc chốt hôm nay?
2. Nếu một dịch vụ chuyển nhóm sau khi dòng phí đã chốt, nên dùng nhóm hiện tại để diễn giải lịch sử không? Vì sao?
3. “Không có giá” khác “có dòng giá 0” ở bằng chứng nào?
4. Tại sao chỉ lưu mã bảng giá và tổng tiền không đủ tái dựng một dòng phí?
5. Quyền xem bảng giá có bao gồm quyền sửa mốc chốt hoặc xem kết quả không?
6. Sự kiện chống lặp có thay thế kiểm soát hai người công bố bảng giá cùng lúc không?
7. Phần trách nhiệm bên chi trả giả lập trên dòng phí có chứng minh đã nhận tiền hoặc đã được bảo hiểm thực tế chấp nhận không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không, vì công bố là trạng thái cho phép tra cứu còn khoảng hiệu lực quyết định mốc nào được áp dụng. Bản công bố tháng 7 để dùng từ tháng 8 không thay giá chốt trong tháng 7.
2. Không. Phải giữ phiên bản danh mục hoặc bản chụp nhóm tại mốc chốt, vì thay phân loại hiện tại không phải sự kiện điều chỉnh dòng cũ.
3. Giá 0 có dòng giá định danh, phạm vi, hiệu lực và phê duyệt hợp lệ; thiếu giá không có bằng chứng đó. Dùng 0 thay lỗi cấu hình sẽ làm hệ thống ghi một quyết định không được duyệt.
4. Thiếu mã dòng giá, dịch vụ/đơn vị, số lượng, mốc chốt, quy tắc làm tròn và phân bổ thì không giải thích được cách ra số cuối. Cần cả tham chiếu và bản chụp những đầu vào quan trọng.
5. Không. Các quyền thuộc những đối tượng và rủi ro khác nhau; người tra giá chỉ được nhận dữ liệu cần thiết, còn sửa mốc hay xem kết quả cần thẩm quyền riêng.
6. Không. Chống lặp ngăn một sự kiện gây tác động nhiều lần; hai công bố khác mã vẫn có thể tạo hai khoảng chồng nhau. Phải bảo đảm quy tắc không trùng tại chính bước công bố trong điều kiện đồng thời.
7. Không. Đó chỉ là trách nhiệm theo quy tắc giả lập của ca; ghi nhận thu và xác nhận chấp nhận là những dữ kiện riêng. Tỷ lệ tự đặt không mô tả quyền lợi bảo hiểm thực tế.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi dòng giá định danh được cơ sở thực hiện, mã dịch vụ, đơn vị, loại tiền và phiên bản danh mục.
- [ ] Khoảng hiệu lực dùng đầu đóng, cuối mở; các phép kiểm ngay trước/đúng/sau mốc đổi giá cho đúng một kết quả hoặc lỗi thiếu giá rõ ràng.
- [ ] Ngày so sánh được lấy từ mốc chốt đã xác thực theo múi giờ cơ sở, không lấy múi giờ trình duyệt hoặc ngày nhận tin.
- [ ] Kiểm tra chồng lấn vẫn đúng khi hai người công bố đồng thời; thiếu/trùng giá không sinh dòng phí.
- [ ] Vai trò soạn, duyệt, sửa mốc và điều chỉnh có phạm vi rõ; phê duyệt giả lập truy được người, lý do và thời điểm.
- [ ] Dòng phí giữ mã phiên bản, mã dòng giá và bản chụp số lượng/đơn giá/quy tắc đã áp dụng; phiên bản cũ còn tra cứu được.
- [ ] Kiểm chứng L2: 1,333 × 67.500 = 89.977,5 → 89.978; phân bổ 35.991 + 53.987 khớp thành tiền.
- [ ] Kiểm chứng tổng ban đầu 214.978 = 85.991 + 128.987; sau đảo L2 còn 125.000 = 50.000 + 75.000.
- [ ] Gửi lại xác nhận hoặc hủy không tăng/giảm lần hai; hai yêu cầu hợp lệ khác mã không bị coi là một.
- [ ] Nghĩa vụ hoàn 35.991 được phân biệt với sự kiện xác nhận hoàn; bài không tạo yêu cầu thu/hoàn hay giao dịch thật.
- [ ] Đặt trùng lịch, gộp hồ sơ có duyệt và sửa kết quả có phiên bản không tự tính lại giá hay cấp thêm quyền truy cập.
- [ ] Tất cả mã, tỷ lệ, giá và phê duyệt đều được ghi rõ là giả lập; nguồn tham khảo không bị diễn giải thành biểu giá, quyền lợi hay quy định áp dụng thực tế.

## Kết luận

Bảng giá đáng tin cậy phải trả lời được đồng thời: **đúng cơ sở, đúng dịch vụ và đơn vị, đúng khoảng hiệu lực, đúng phiên bản và đúng dấu vết chốt giá**. Nhóm dịch vụ giúp tổ chức dữ liệu nhưng không thay mã dịch vụ; ngày công bố không thay ngày hiệu lực; giá danh mục không thay trách nhiệm của từng bên hoặc số đã ghi nhận thu.

Khi có thay đổi về lịch hẹn, hồ sơ người bệnh, cơ sở thực hiện, yêu cầu dịch vụ hoặc phiên bản kết quả, hãy xác định sự kiện đó có thực sự làm phát sinh điều chỉnh giá hay không. Nếu có, ghi nhận thay đổi có tham chiếu và thẩm quyền. Nếu không, giữ nguyên giá lịch sử thay vì tính lại từ bảng hiện hành.

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây dùng để đối chiếu cách tách cấu hình giá, phát sinh dịch vụ, chứng từ và nguồn gốc phiên bản. Mô hình, JSON và chính sách trong bài là thiết kế học tập riêng, không phải tài nguyên FHIR hoàn chỉnh hay ánh xạ bắt buộc 1–1; các nguồn không cung cấp biểu giá hoặc tỷ lệ phân bổ giả lập của ca.

1. [HL7 FHIR R4 — ChargeItemDefinition](https://hl7.org/fhir/R4/chargeitemdefinition.html): Tra cứu thuộc tính và quy tắc xác định giá, điều kiện áp dụng, phiên bản và khoảng hiệu lực của định nghĩa tính phí.
2. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): Đối chiếu phát sinh dịch vụ, số lượng và ngữ cảnh; phân biệt dữ liệu đầu vào tính phí với giao dịch tiền thực tế.
3. [HL7 FHIR R4 — Invoice](https://hl7.org/fhir/R4/invoice.html): Tra cứu các dòng và thành phần giá của chứng từ, tách khỏi cấu hình định nghĩa giá; không thay quy định hóa đơn thực tế.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu cách mô tả hoạt động, chủ thể và nguồn liên quan khi tạo hoặc sửa một phiên bản dữ liệu.
