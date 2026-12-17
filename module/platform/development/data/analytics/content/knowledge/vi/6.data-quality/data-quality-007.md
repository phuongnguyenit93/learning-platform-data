# Kiểm tra thay đổi định nghĩa, đơn vị và mã danh mục

> **Chương:** Chất lượng dữ liệu  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao dữ liệu vẫn “đúng kiểu” nhưng KPI lại sai?

Một bảng vẫn có đủ cột, truy vấn SQL chạy thành công, số dòng không giảm, nhưng chỉ số doanh thu bỗng tăng 1.000 lần hoặc tỷ lệ hoàn tất giao dịch đột ngột về 0. Nguyên nhân có thể là **định nghĩa nghiệp vụ, đơn vị đo hoặc hệ thống mã danh mục đã thay đổi** mà mã phân tích chưa được cập nhật.

Đây là loại lỗi chất lượng dữ liệu khó phát hiện nếu chỉ kiểm tra kiểu dữ liệu, giá trị null và bản ghi trùng. Ba dạng thay đổi cần phân biệt:

1. **Thay đổi định nghĩa (semantic drift):** cùng tên cột nhưng diễn đạt một khái niệm nghiệp vụ khác, hoặc cùng KPI nhưng tử số, mẫu số, điều kiện hợp lệ bị sửa.
2. **Thay đổi đơn vị (unit drift):** giá trị vẫn là số nhưng chuyển từ nghìn đồng sang đồng, từ giây sang mili giây, từ tỷ lệ 0–1 sang phần trăm 0–100 hoặc đổi cách làm tròn.
3. **Thay đổi mã danh mục (categorical/code drift):** hệ thống đổi mã trạng thái, tách/gộp nhóm, thêm giá trị mới, đổi ý nghĩa mã cũ hoặc thay đổi thời gian hiệu lực của bảng ánh xạ.

Mục tiêu của bước kiểm tra là bảo vệ **tính so sánh của dữ liệu qua phiên bản và thời gian**, để khám phá, kiểm định giả thuyết, phân tích A/B, phân khúc hay dự báo đều dựa trên những biến có ý nghĩa nhất quán.

| Lớp thay đổi | Ví dụ | Lỗi khi không xử lý | Kiểm soát chính |
| --- | --- | --- | --- |
| Định nghĩa | Trạng thái \`DONE\` mới chỉ có nghĩa “đã trả tài sản”, chưa chắc đã thanh toán | Đếm quá nhiều hợp đồng hoàn tất hợp lệ | Data contract có phiên bản, quy tắc chỉ số và kiểm tra nghiệp vụ |
| Đơn vị | \`amount\` từ **nghìn VND** thành **VND** | Doanh thu bị lệch 1.000 lần | Gắn đơn vị ở nguồn; chuyển đổi rõ ràng và kiểm tra biên |
| Mã danh mục | \`ORG\` chuyển thành \`DIRECT\`/\`SEO\`, thêm \`AFFILIATE\` | Mất phân khúc, tạo nhóm null hoặc tính sai tỷ trọng | Bảng mã có hiệu lực, ánh xạ được duyệt, cảnh báo mã lạ |
| Định nghĩa thời gian | \`completed_at\` đổi từ thời gian thanh toán sang thời gian trả tài sản | Giao dịch bị dồn sai ngày/kỳ | Mô tả event time, độ trễ và quy tắc quy kỳ |
| Grain | Một dòng/hợp đồng đổi thành một dòng/mỗi sự kiện trạng thái | KPI và tổng tiền bị nhân bản | Khóa nghiệp vụ, kiểm tra độ hạt và phép nối |

**Nguyên tắc:** “Tên cột không đổi” không chứng minh “ý nghĩa không đổi”. Cần kiểm tra hợp đồng dữ liệu và bằng chứng từ hệ thống nguồn trước khi so sánh các giai đoạn.

## 2. Một tình huống xuyên suốt: nâng cấp dữ liệu giao dịch thuê

Giả sử nền tảng cho thuê có hai phiên bản dữ liệu, và đội phân tích cần báo cáo số giao dịch **đã trả tài sản, đã thanh toán đủ** cùng **tổng giá trị thuê gộp của các giao dịch ấy**.

Tất cả các bản ghi và con số dưới đây là **giả định phục vụ học tập**. Đây không phải dữ liệu khách hàng hay hệ thống thật.

### Quy ước trước và sau khi đổi hệ thống

| Trường / khái niệm | Phiên bản v1, kỳ tháng 6/2026 | Phiên bản v2, kỳ tháng 7/2026 |
| --- | --- | --- |
| Một dòng biểu diễn | Một \`rental_id\` | Một \`rental_id\` |
| Trạng thái | \`COMPLETED\` = đã trả tài sản **và** thanh toán đủ; \`CANCELLED\` = hủy | \`DONE\` = đã trả tài sản; \`CANCEL\` = hủy |
| Kiểm tra thanh toán | Bao hàm trong \`COMPLETED\`, theo hợp đồng dữ liệu v1 | Cần kiểm tra riêng \`settled = true\` |
| Kiểm tra trả tài sản | Bao hàm trong \`COMPLETED\` | \`returned = true\` |
| Giá trị hợp đồng | \`amount_raw\` tính bằng **nghìn VND** | \`amount_raw\` tính bằng **VND** |
| Kênh organic | Mã \`ORG\` | Mã \`DIRECT\`, \`SEO\` |
| Kênh paid | Mã \`ADS\` | Mã \`PERFORMANCE\` |
| Mã mới chưa thống nhất | Không có | \`AFFILIATE\` chưa được duyệt cách xếp vào nhóm báo cáo |

Ở v1, nhóm dữ liệu có xác nhận nghiệp vụ rằng \`COMPLETED\` nghĩa là **đã trả và đã thanh toán**. Ở v2, chỉ nhìn \`DONE\` sẽ **không đủ**. Do đó không thể đơn giản đổi tên \`DONE → COMPLETED\` rồi dùng lại toàn bộ câu truy vấn cũ.

### Dữ liệu thô minh họa

| \`rental_id\` | Phiên bản | \`status_code\` | \`returned\` | \`settled\` | \`amount_raw\` | \`channel_code\` |
| --- | --- | --- | --- | --- | ---: | --- |
| R101 | v1 | COMPLETED | — | — | 800 | ORG |
| R102 | v1 | COMPLETED | — | — | 450 | ADS |
| R103 | v1 | CANCELLED | — | — | 300 | ADS |
| R104 | v1 | COMPLETED | — | — | 600 | ORG |
| R201 | v2 | DONE | true | true | 900.000 | DIRECT |
| R202 | v2 | DONE | true | false | 500.000 | PERFORMANCE |
| R203 | v2 | CANCEL | false | false | 300.000 | PERFORMANCE |
| R204 | v2 | DONE | true | true | 750.000 | SEO |
| R205 | v2 | DONE | true | true | 1.200.000 | PERFORMANCE |
| R206 | v2 | DONE | true | true | 350.000 | AFFILIATE |

**Định nghĩa KPI dùng để đối chiếu:**

- **Completed and settled rentals:** đếm **mỗi rental_id một lần** nếu giao dịch đã trả tài sản **và** thanh toán đầy đủ; các giao dịch hủy hoặc chưa thanh toán đủ không tính.
- **Completed and settled gross contract value:** tổng giá trị gộp của đúng những giao dịch trên, **chuẩn hóa về VND**. Đây là giá trị hợp đồng gộp phục vụ ví dụ, **không tự đồng nghĩa doanh thu ghi nhận theo chuẩn kế toán hay lợi nhuận**.
- **Kênh:** dùng mã nguồn được quy về phân khúc có kiểm soát; mã chưa xác định giữ \`UNMAPPED\` và được đưa vào báo cáo chất lượng dữ liệu, **không loại khỏi tổng KPI**.

Với những quy tắc này, các giá trị có thể tự kiểm tra bằng tay:

| Kết quả chuẩn hóa | v1 (4 bản ghi nguồn) | v2 (6 bản ghi nguồn) |
| --- | ---: | ---: |
| Giao dịch đạt điều kiện | 3 | 4 |
| Giá trị gộp đạt điều kiện, VND | 1.850.000 | 3.200.000 |
| Số giao dịch organic đạt điều kiện | 2 | 2 |
| Số giao dịch paid đạt điều kiện | 1 | 1 |
| Số giao dịch \`UNMAPPED\` đạt điều kiện | 0 | 1 |

Ở v2, R202 có \`DONE\` nhưng \`settled=false\`, vì thế **không đạt** định nghĩa KPI. R206 vẫn đạt điều kiện hoàn tất/thanh toán và góp **350.000 VND** vào tổng, nhưng phân khúc của nó **chưa được phép tự suy đoán**.

Hai kỳ có quy mô mẫu khác nhau và không có đối chứng nhân quả; mục đích ví dụ là **kiểm tra chất lượng phép đo**, không khẳng định sản phẩm tăng trưởng hay hệ thống mới làm tăng giá trị thuê.

## 3. Phân biệt đổi tên, đổi cấu trúc và đổi ngữ nghĩa

Một thay đổi kỹ thuật không phải lúc nào cũng là thay đổi nghiệp vụ, và ngược lại.

| Loại | Ví dụ | Điều cần xác nhận |
| --- | --- | --- |
| **Đổi tên** | \`rental_total\` thành \`amount_raw\` | Định nghĩa và đơn vị có thực sự giữ nguyên? |
| **Đổi kiểu** | \`amount\` dạng chuỗi thành số nguyên | Quy tắc parse, làm tròn, null, giá trị âm |
| **Đổi độ hạt** | Một dòng/rental thành một dòng/rental–status event | Cách lấy trạng thái cuối và tránh nhân bản |
| **Đổi định nghĩa** | \`DONE\` từ “đã trả và thanh toán” thành “đã trả” | Điều kiện bổ sung để tái tạo KPI cũ |
| **Đổi phạm vi** | KPI từ tất cả giao dịch sang chỉ giao dịch không hoàn tiền | KPI đã khác, cần phiên bản mới và có thể tính lại lịch sử |
| **Đổi đơn vị** | Nghìn VND thành VND | Hệ số chuyển đổi, tiền tệ gốc, độ chính xác |
| **Đổi danh mục** | Một kênh \`ORG\` tách thành \`DIRECT\` và \`SEO\` | Quy tắc ánh xạ nhiều–một, mốc hiệu lực, chủ sở hữu |

**Schema validation** phát hiện trường bị xóa, thay kiểu hoặc thiếu bắt buộc. **Semantic validation** phát hiện ý nghĩa KPI thay đổi dù schema vẫn hợp lệ. Hai loại kiểm tra bổ sung nhau; kiểm tra schema đạt không có nghĩa chất lượng dữ liệu nghiệp vụ đạt.

### Câu hỏi phải đặt cho chủ sở hữu nguồn

Khi thấy thay đổi, đừng vội tự sửa bằng một phép thay chuỗi. Hãy xác nhận:

1. Thay đổi xảy ra **khi nào**? Có mốc hiệu lực theo thời gian nghiệp vụ hay theo phiên bản hệ thống?
2. Áp dụng với **mọi bản ghi** hay chỉ dữ liệu mới? Có backfill lịch sử không?
3. Có giai đoạn **hai phiên bản cùng tồn tại** (dual-write, batch cũ/mới) không?
4. Có thay đổi ý nghĩa, phạm vi, đơn vị, trạng thái null, tập mã hoặc khóa nghiệp vụ không?
5. Có dữ liệu **đối chiếu được bằng tay** hoặc bản hợp đồng dữ liệu do nguồn xác nhận không?
6. Ai phê duyệt mapping, ngưỡng cảnh báo và thời điểm được đưa vào dashboard chính thức?

Nên lưu các câu trả lời trong **data contract có phiên bản** hoặc nhật ký thay đổi có thể truy vết.

## 4. Kiểm tra thay đổi định nghĩa KPI

### 4.1. Viết metric specification trước khi so sánh

Trước khi xem xu hướng, phải mô tả đủ các yếu tố dưới đây:

| Thành phần | Ví dụ cần điền cho KPI hoàn tất và thanh toán |
| --- | --- |
| Mục đích | Đo số hợp đồng đã hoàn thành nghĩa vụ trả tài sản và thanh toán |
| Đơn vị / grain | Một \`rental_id\` duy nhất |
| Điều kiện hợp lệ | \`returned\` và \`settled\`; quy tắc tương đương theo từng phiên bản nguồn |
| Ngoại lệ | Hủy, chưa thanh toán, tranh chấp, hoàn tiền: xử lý theo định nghĩa được duyệt |
| Thời điểm ghi nhận | Thời điểm nghiệp vụ đạt **đủ hai điều kiện**; phải xác định chính xác từ lịch sử sự kiện |
| Cửa sổ kỳ báo cáo | \`[period_start, period_end)\`, có múi giờ và độ trễ đồng bộ |
| Giá trị tiền | Tổng giá trị gộp của tập hợp giao dịch hợp lệ, đơn vị VND |
| Quy tắc distinct | Không đếm nhiều dòng trạng thái của cùng \`rental_id\` |
| Phiên bản công thức | Ví dụ \`completed_settled_v1\`, ánh xạ v1/v2 được duyệt |
| Chủ sở hữu | Người phụ trách nghiệp vụ và người phụ trách dữ liệu |
| Kiểm tra đối soát | Tập bản ghi hợp lệ, tổng theo phiên bản và phân khúc |

Đối với dữ liệu thật, **thời điểm hoàn tất KPI** có thể là lúc đạt điều kiện sau cùng giữa trả tài sản và thanh toán, chứ không nhất thiết là lúc chuyển trạng thái \`DONE\`. Phải kiểm chứng event time trước khi tính chỉ số theo ngày/tháng.

### 4.2. Dùng quy tắc tương đương có điều kiện

Với dữ liệu minh họa:

\[
\operatorname{eligible}(r)=
\begin{cases}
[\text{status}=\text{COMPLETED}], & \text{v1, theo hợp đồng dữ liệu đã xác nhận};\\
[\text{status}=\text{DONE}]
\land [\text{returned}=true]
\land [\text{settled}=true], & \text{v2}.
\end{cases}
\]

Dấu ngoặc vuông biểu diễn một điều kiện đúng/sai. Đối với v2, R202 \`DONE\` nhưng chưa thanh toán nên phải **bị loại khỏi KPI**; R203 \`CANCEL\` cũng không đạt.

Cần phân biệt:

- **Chuẩn hóa để so sánh:** quy các nguồn về cùng một **định nghĩa đo được bằng dữ liệu có sẵn và được xác nhận**.
- **Thay đổi thật của metric:** nếu v1 không lưu điều kiện thanh toán và trạng thái \`COMPLETED\` thực ra không bảo đảm đã thanh toán, **không thể tự dựng lại KPI cũ**. Khi thiếu bằng chứng, đánh dấu giai đoạn không so sánh được hoặc tìm nguồn bổ sung.
- **Mốc thay đổi:** một bản ghi chạy qua hệ thống v2 sau khi chuyển đổi có thể thuộc kỳ nghiệp vụ cũ. Vì vậy ưu tiên **source_version có căn cứ** thay vì đoán phiên bản chỉ từ tháng.

### 4.3. Kiểm tra thay đổi định nghĩa trong kết quả

Một quy trình chẩn đoán có thể dùng:

1. So **số dòng, số rental_id**, trạng thái thô và trạng thái đã quy đổi.
2. Kiểm tra tương quan giữa các trường nguồn: ví dụ ở v2 có bao nhiêu \`DONE\` nhưng \`settled=false\`?
3. Lấy mẫu bản ghi sát thời điểm chuyển đổi và đối chiếu lịch sử sự kiện nguồn.
4. Nếu có giai đoạn ghi song song, tính cùng KPI bằng **hai quy tắc đã duyệt** trên cùng một tập người/giao dịch, rồi giải thích mọi khác biệt.
5. Báo rõ **break in series** nếu dữ liệu không đủ tái tính lịch sử.

Không được “làm mượt” đồ thị để che giấu chỗ định nghĩa KPI đổi. Một điểm gãy có thể là thay đổi nghiệp vụ thật, thay đổi cách đo hoặc cả hai; muốn kết luận phải điều tra riêng.

## 5. Kiểm tra đơn vị đo và quy tắc chuyển đổi

Đơn vị là một phần của **ngữ nghĩa cột**, không chỉ là chú thích hiển thị. Cùng giá trị \`800\` có thể là 800 VND, 800 nghìn VND, 800 USD hoặc 800 đơn vị tiền nhỏ nhất của hệ thống thanh toán.

### 5.1. Các loại thay đổi đơn vị thường gặp

| Trường | Từ | Sang | Rủi ro |
| --- | --- | --- | --- |
| Giá trị tiền | nghìn VND | VND | Chênh 1.000 lần |
| Thời gian xử lý | giây | mili giây | Chênh 1.000 lần |
| Khối lượng | gram | kilogram | Chênh 1.000 lần |
| Độ dài | centimet | mét | Chênh 100 lần |
| Tỷ lệ chuyển đổi | \(0{,}24\) (fraction) | \(24\) (percentage points as 24%) | Chênh 100 lần khi vẽ/báo cáo |
| Giá trị phần trăm | \(24\%\) | \(0{,}24\) | Dễ nhân/chia 100 hai lần |
| Giá trị tiền | VND | đơn vị tiền khác | Cần tỷ giá, thời điểm quy đổi và nguồn tỷ giá; **không** chỉ nhân một hằng số cố định |

Trong ví dụ, chuẩn hóa giá trị thô của v1/v2 sang VND:

\[
\operatorname{amount\_vnd}(r)=
\begin{cases}
1000\times\operatorname{amount\_raw}(r), & \text{v1};\\
\operatorname{amount\_raw}(r), & \text{v2}.
\end{cases}
\]

R101: \(800\) nghìn VND \(=800.000\) VND. R201: \(900.000\) VND \(=900.000\) VND. Nếu hệ thống bỏ qua phép chuyển đổi, tổng giá trị hợp đồng giữa hai phiên bản **không còn so sánh được**.

### 5.2. Kiểm tra trước khi chuyển đổi

- **Có metadata đơn vị không?** Tên cột có hậu tố \`_vnd\`, \`_thousand_vnd\`, \`_ms\` hoặc có trường \`currency\`/\`unit\` không?
- **Giá trị gốc có nguyên vẹn không?** Nên giữ giá trị và đơn vị gốc để kiểm toán; tạo cột chuẩn hóa mới.
- **Có làm tròn?** Với tiền, ưu tiên số nguyên ở đơn vị nhỏ nhất hoặc số thập phân chính xác (\`DECIMAL\`/\`NUMERIC\`), tránh lỗi \`float\` không cần thiết.
- **Có các khoản âm?** Hoàn tiền/điều chỉnh âm là nghiệp vụ có thể hợp lệ; không được mặc định ép về 0.
- **Có đổi currency cùng với unit?** VND và USD không thể tự gom bằng một phép nhân 1000.
- **Đã kiểm tra cỡ giá trị sau đổi?** Đặt ngưỡng hợp lý theo nghiệp vụ và cảnh báo bất thường.
- **Có dùng hệ số đúng trong mọi pipeline?** SQL, Python/R, dashboard và export phải thống nhất.

Dấu hiệu median đột ngột tăng hoặc giảm khoảng 1000 lần có thể gợi ý **unit drift** nhưng không chứng minh chắc chắn. Tăng trưởng kinh doanh, thay đổi cơ cấu đơn hoặc lỗi import cũng có thể tạo ra biến động tương tự. Bằng chứng quyết định là **tài liệu nguồn, schema contract và mẫu giao dịch đối chiếu**.

## 6. Kiểm tra mã danh mục: mã gốc, nhãn chuẩn và thời gian hiệu lực

Mã danh mục thường gặp ở \`status_code\`, \`channel_code\`, loại sản phẩm, tỉnh/thành, nhóm giá, đối tác và phương thức thanh toán.

### 6.1. Tách mã nguồn và danh mục báo cáo

Đừng sửa trực tiếp \`channel_code\` trong dữ liệu gốc. Nên lưu:

- **\`raw_channel_code\`:** mã như nguồn đã gửi.
- **\`source_version\`:** phiên bản schema hoặc bảng mã có căn cứ.
- **\`standard_channel\`:** nhãn đã quy chuẩn, ví dụ \`organic\`/\`paid\`/\`UNMAPPED\`.
- **\`mapping_version\` và mốc hiệu lực:** quy tắc nào được dùng để chuyển đổi.
- **\`mapping_status\`:** đã duyệt, chờ xác minh hoặc không có mã.

Ví dụ bảng ánh xạ đã duyệt:

| Source version | Mã gốc | Nhãn chuẩn | Trạng thái |
| --- | --- | --- | --- |
| v1 | ORG | organic | APPROVED |
| v1 | ADS | paid | APPROVED |
| v2 | DIRECT | organic | APPROVED |
| v2 | SEO | organic | APPROVED |
| v2 | PERFORMANCE | paid | APPROVED |
| v2 | AFFILIATE | UNMAPPED | CẦN PHÊ DUYỆT |

Không được tự mặc định \`AFFILIATE\` là organic hay paid chỉ vì tên mã có vẻ gợi ý. Có thể affiliate là đối tác trả phí, hợp tác doanh thu, kênh giới thiệu hoặc một loại kênh độc lập. **Người sở hữu nghiệp vụ** cần quyết định cách phân nhóm trước khi kết quả theo kênh được xem là hoàn chỉnh.

### 6.2. Đổi tên, tách mã, gộp mã và tái sử dụng mã

| Tình huống | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Đổi tên một–một | \`ADS\` → \`PERFORMANCE\`, nếu ý nghĩa đã được xác nhận giữ nguyên | Ánh xạ theo phiên bản, kiểm tra đối soát |
| Tách một–nhiều | \`ORG\` → \`DIRECT\`, \`SEO\` | Gộp về \`organic\` nếu mục tiêu so sánh kênh cấp cao; không tự phân rã lịch sử thành hai mã mới |
| Gộp nhiều–một | Nhiều nguồn paid quy về \`paid\` | Mất chi tiết là chủ ý, phải ghi rõ |
| Mã mới | \`AFFILIATE\` | Giữ \`UNMAPPED\`, cảnh báo và chờ duyệt |
| Tái sử dụng mã | \`P\` từng là paid, sau chuyển thành partner | Ánh xạ cần **valid_from/valid_to** hoặc source version; không dùng một từ điển mã bất biến |
| Đổi ngôn ngữ/nhãn | \`Hoàn tất\` → \`Completed\` | Xác minh nghĩa nghiệp vụ, không so chuỗi hiển thị |
| Giá trị null | Không có \`channel_code\` | Phân biệt \`MISSING\` với mã có giá trị nhưng chưa mapping |

Với hệ thống có giai đoạn chuyển đổi phức tạp, dùng bảng mapping có các trường như:

~~~text
source_system
source_version
raw_code
standard_code
valid_from
valid_to_exclusive
mapping_version
approval_status
approved_by
approved_at
~~~

Khóa tra cứu thực tế có thể cần **hệ nguồn + phiên bản + mã + khoảng hiệu lực**. Kiểm tra các khoảng hiệu lực không chồng lấn với cùng khóa nghiệp vụ, hoặc định nghĩa rõ quy tắc ưu tiên. Nếu cùng mã có hai mapping cùng lúc mà không có quy tắc xử lý, không nên chọn ngẫu nhiên một dòng trong phép join.

### 6.3. Kiểm tra mã lạ và bao phủ mapping

Có thể đặt các KPI kiểm tra:

\[
\text{Unmapped rate}
=\frac{\text{Số bản ghi có mã hợp lệ nhưng chưa map được}}
{\text{Tổng số bản ghi trong phạm vi kiểm tra}}.
\]

Trong tập **giao dịch đủ điều kiện v2**, có bốn bản ghi, trong đó R206 là \`AFFILIATE\` chưa map:

\[
\text{Unmapped rate}_{v2,\ eligible}
=\frac{1}{4}=\boxed{25\%}.
\]

Đây là **tỷ lệ trên số giao dịch đủ điều kiện**, không phải 1/6 toàn bộ bản ghi nguồn. Khi báo cáo tỷ lệ thiếu mapping phải ghi rõ mẫu số: **toàn bộ dòng nguồn**, **giao dịch đủ điều kiện** hay **tổng giá trị tiền**.

Chỉ số unmapped có thể theo dõi thêm theo kênh, phiên bản, ngày và tầm quan trọng kinh doanh. Mức 25% trong ví dụ nhỏ là đáng chú ý, nhưng **ngưỡng cảnh báo phải được thỏa thuận theo rủi ro từng KPI**, không chọn sau khi thấy kết quả.

## 7. Phát hiện thay đổi trước khi chúng đi vào dashboard

Kiểm tra chất lượng nên kết hợp **tín hiệu kỹ thuật**, **quy tắc nghiệp vụ** và **đối chiếu kết quả**.

| Nhóm kiểm tra | Câu hỏi phát hiện | Ví dụ quy tắc |
| --- | --- | --- |
| Schema | Có cột mới/mất, đổi kiểu, đổi nullability? | So schema hiện tại với data contract |
| Định nghĩa | Cột/trạng thái còn phản ánh cùng nghiệp vụ? | \`DONE\` cần \`returned\` và \`settled\` |
| Đơn vị | Giá trị có cùng currency, đơn vị và độ chính xác? | Chuyển \`thousand_vnd × 1000\` sang VND |
| Danh mục | Có mã mới, mã cũ biến mất, null hoặc mapping chồng lấn? | Báo \`AFFILIATE\` là mã mới chờ duyệt |
| Grain và uniqueness | Mỗi rental_id có đúng một dòng bản ghi phân tích? | \`COUNT(*)\` so \`COUNT(DISTINCT rental_id)\` |
| Tính hợp lệ | Giá trị có phù hợp trạng thái và thời gian? | \`settled=true\` phải có bằng chứng thanh toán nếu KPI yêu cầu |
| Phân phối | Tỷ lệ trạng thái, median tiền, tỷ trọng kênh đổi bất thường? | Cảnh báo mức thay đổi vượt ngưỡng đã định |
| Đối soát | Tổng chuẩn hóa khớp với sổ nguồn/logic cũ trong kỳ chồng lấn? | So cùng tập bản ghi và giải thích mọi chênh lệch |
| Lineage | Dataset nào, phiên bản nào và thời điểm nào tạo KPI? | Lưu run_id, metric_version, mapping_version |

### Baseline trước–sau không đủ để khẳng định lỗi

Tăng trưởng thật, thay đổi mùa vụ hoặc thay đổi tệp khách hàng có thể làm phân phối đổi hợp lệ. Dùng cảnh báo thống kê để **điều tra**, rồi xác minh bằng metadata và bản ghi mẫu. Ngược lại, lỗi ngữ nghĩa đôi khi không tạo biến động lớn về tổng KPI, chẳng hạn hai nhóm mã bị đổi nhãn cho nhau nhưng tổng vẫn giữ nguyên.

Để phát hiện sớm, cần giám sát cả **tổng số liệu** lẫn **danh mục, đơn vị, định nghĩa và phân bổ theo phiên bản**.

## 8. Quy trình kiểm tra thay đổi khi tiếp nhận một nguồn dữ liệu mới

Một quy trình thực tế gồm các cổng chất lượng từ trước khi triển khai đến sau khi công bố.

~~~mermaid
flowchart TD
    A["Nhận thông báo thay đổi / phát hiện drift"] --> B["Đối chiếu data contract và lịch sử phiên bản"]
    B --> C["Xác nhận định nghĩa, đơn vị, mã và ngày hiệu lực"]
    C --> D{"Có đủ bằng chứng để chuẩn hóa?"}
    D -- "Không" --> E["Cách ly hoặc gắn cờ; chuyển owner xác minh"]
    D -- "Có" --> F["Chuẩn hóa vào lớp dữ liệu phân tích"]
    F --> G["Test schema + semantic + mapping + grain"]
    G --> H{"Đối soát đạt ngưỡng?"}
    H -- "Không" --> I["Điều tra bản ghi và nguyên nhân"]
    I --> F
    H -- "Có" --> J["Phê duyệt phiên bản metric/mapping"]
    J --> K["Dual-run, giám sát và công bố có dấu phiên bản"]
~~~

Các bước cụ thể:

1. **Ghi nhận thay đổi:** nguồn, người yêu cầu, ngày công bố, ngày hiệu lực, dữ liệu ảnh hưởng và dashboard sử dụng.
2. **Lưu bản contract cũ/mới:** schema, định nghĩa kinh doanh, đơn vị, tập mã, khóa, nullability và thời gian hiệu lực.
3. **Chọn bộ dữ liệu mẫu đối chiếu:** bản ghi bình thường, ở ranh giới kỳ, giá trị 0/âm/null, mã chưa biết và sự kiện chuyển trạng thái.
4. **Thiết kế lớp chuẩn hóa:** tách \`raw_*\` khỏi \`canonical_*\`; khai báo chuyển đổi theo phiên bản, không đổi nghĩa dữ liệu gốc.
5. **Kiểm tra tự động:** khóa duy nhất, đơn vị, enum, completeness, không chồng lấn mapping, điều kiện trạng thái, tổng trước–sau.
6. **Chạy song song khi khả thi:** cùng tập bản ghi đi qua cả logic cũ và mới; lập bảng giải thích chênh lệch, không chỉ so hai tháng khác nhau.
7. **Đặt tiêu chí phát hành:** xác định KPI nào được phép công bố dù có \`UNMAPPED\`, KPI nào phải chặn, ai có quyền duyệt ngoại lệ.
8. **Giữ khả năng truy vết:** \`source_version\`, \`metric_version\`, \`mapping_version\`, \`run_id\`, bản dữ liệu và biên bản phê duyệt.
9. **Theo dõi sau triển khai:** tỷ lệ mã lạ, đổi đơn vị, chênh lệch tổng, dữ liệu đến muộn và hệ số chuyển đổi bất thường.

**Không tự “sửa sạch” toàn bộ lịch sử** chỉ vì muốn biểu đồ liên tục. Nếu dữ liệu cũ không thể tái tính cùng định nghĩa, nên gắn đường phân chia rõ tại mốc thay đổi và hạn chế các so sánh không hợp lệ.

## 9. Python: chuẩn hóa theo phiên bản và kiểm tra kết quả

Đoạn Python dưới đây dùng **đúng các bản ghi giả định ở mục 2**, không cần kết nối hệ thống thật. Mã minh họa nguyên tắc **fail fast** với phiên bản hoặc trạng thái không xác định, đồng thời giữ mã kênh chưa được duyệt trong nhóm \`UNMAPPED\`.

~~~python
import pandas as pd

records = [
    # Phiên bản v1: amount_raw tính bằng nghìn VND.
    dict(rental_id="R101", version="v1", status="COMPLETED",
         amount_raw=800, channel="ORG"),
    dict(rental_id="R102", version="v1", status="COMPLETED",
         amount_raw=450, channel="ADS"),
    dict(rental_id="R103", version="v1", status="CANCELLED",
         amount_raw=300, channel="ADS"),
    dict(rental_id="R104", version="v1", status="COMPLETED",
         amount_raw=600, channel="ORG"),

    # Phiên bản v2: amount_raw tính bằng VND.
    dict(rental_id="R201", version="v2", status="DONE",
         returned=True, settled=True,
         amount_raw=900_000, channel="DIRECT"),
    dict(rental_id="R202", version="v2", status="DONE",
         returned=True, settled=False,
         amount_raw=500_000, channel="PERFORMANCE"),
    dict(rental_id="R203", version="v2", status="CANCEL",
         returned=False, settled=False,
         amount_raw=300_000, channel="PERFORMANCE"),
    dict(rental_id="R204", version="v2", status="DONE",
         returned=True, settled=True,
         amount_raw=750_000, channel="SEO"),
    dict(rental_id="R205", version="v2", status="DONE",
         returned=True, settled=True,
         amount_raw=1_200_000, channel="PERFORMANCE"),
    dict(rental_id="R206", version="v2", status="DONE",
         returned=True, settled=True,
         amount_raw=350_000, channel="AFFILIATE"),
]

df = pd.DataFrame(records)
assert df["rental_id"].notna().all()
assert df["rental_id"].is_unique
assert df["amount_raw"].notna().all()
assert (df["amount_raw"] >= 0).all()  # Chỉ hợp lệ cho bộ mẫu không có hoàn tiền.

def completed_and_settled(row):
    if row["version"] == "v1":
        if row["status"] not in {"COMPLETED", "CANCELLED"}:
            raise ValueError(f"Unknown v1 status: {row['status']}")
        # Hợp đồng dữ liệu v1 xác nhận COMPLETED bao hàm đã trả và thanh toán.
        return row["status"] == "COMPLETED"

    if row["version"] == "v2":
        if row["status"] not in {"DONE", "CANCEL"}:
            raise ValueError(f"Unknown v2 status: {row['status']}")
        if pd.isna(row["returned"]) or pd.isna(row["settled"]):
            raise ValueError(f"Missing v2 flags for {row['rental_id']}")
        # KPI đòi cả ba điều kiện; DONE một mình chưa đủ.
        return (
            row["status"] == "DONE"
            and row["returned"] is True
            and row["settled"] is True
        )

    raise ValueError(f"Unknown schema version: {row['version']}")

channel_map = {
    "v1": {"ORG": "organic", "ADS": "paid"},
    "v2": {
        "DIRECT": "organic",
        "SEO": "organic",
        "PERFORMANCE": "paid",
        # AFFILIATE chưa được chủ sở hữu nghiệp vụ phê duyệt.
    },
}
unit_factor = {"v1": 1_000, "v2": 1}

df["eligible"] = df.apply(completed_and_settled, axis=1)

def canonical_channel(row):
    mapping = channel_map.get(row["version"])
    if mapping is None:
        raise ValueError(f"Unknown mapping version: {row['version']}")
    return mapping.get(row["channel"], "UNMAPPED")

df["standard_channel"] = df.apply(canonical_channel, axis=1)
df["amount_vnd"] = df.apply(
    lambda row: int(row["amount_raw"]) * unit_factor[row["version"]],
    axis=1,
)
df["eligible_value_vnd"] = df["amount_vnd"].where(df["eligible"], 0)

summary = df.groupby("version", sort=True).agg(
    source_records=("rental_id", "size"),
    completed_settled=("eligible", "sum"),
    gross_value_vnd=("eligible_value_vnd", "sum"),
)
print(summary)

# Đối chiếu với bộ dữ liệu ví dụ.
assert int(summary.loc["v1", "completed_settled"]) == 3
assert int(summary.loc["v1", "gross_value_vnd"]) == 1_850_000
assert int(summary.loc["v2", "completed_settled"]) == 4
assert int(summary.loc["v2", "gross_value_vnd"]) == 3_200_000

eligible = df.loc[df["eligible"]]
channel_counts = (
    eligible.groupby(["version", "standard_channel"])
    .size()
    .rename("rentals")
)
print(channel_counts)

assert channel_counts.loc[("v1", "organic")] == 2
assert channel_counts.loc[("v1", "paid")] == 1
assert channel_counts.loc[("v2", "organic")] == 2
assert channel_counts.loc[("v2", "paid")] == 1
assert channel_counts.loc[("v2", "UNMAPPED")] == 1

unmapped_v2 = eligible.loc[
    (eligible["version"] == "v2")
    & (eligible["standard_channel"] == "UNMAPPED")
]
unmapped_rate = len(unmapped_v2) / int(
    summary.loc["v2", "completed_settled"]
)
assert unmapped_rate == 0.25
print(f"Unmapped among eligible v2 rentals: {unmapped_rate:.1%}")
~~~

**Giới hạn của mã minh họa:**

- Dữ liệu \`version\` được gán sẵn theo **nguồn xác nhận**; mã này không tự phát hiện phiên bản sản xuất.
- \`is True\` hoạt động với các giá trị boolean Python đã đưa vào bộ mẫu. Trong pipeline thật, cột có thể dùng kiểu \`numpy.bool_\`, chuỗi \`"true"\` hoặc \`0/1\`; phải **parse và kiểm tra kiểu boolean** trước khi dùng, không chuyển chuỗi bằng \`bool("false")\` vì kết quả là \`True\`.
- Quy tắc \`amount_raw >= 0\` áp dụng riêng cho ví dụ hợp đồng gộp không có hoàn tiền. Dữ liệu thanh toán thực có điều chỉnh âm cần mô hình riêng.
- Kết quả đúng số học chưa đủ chứng minh **ngữ nghĩa v1/v2** đã đúng; cần đối chiếu với hệ nguồn và đại diện nghiệp vụ.

### Vì sao xử lý \`UNMAPPED\` theo cách này?

Tổng KPI của v2 vẫn có bốn giao dịch và 3.200.000 VND. Nếu lọc bỏ R206 vì không map được \`AFFILIATE\`, tổng sẽ bị giảm sai xuống **ba giao dịch và 2.850.000 VND**. Cách đúng là **giữ toàn bộ giao dịch đủ điều kiện**, biểu thị \`UNMAPPED\` minh bạch và chặn/đánh dấu chưa hoàn chỉnh đối với **phân tích kênh** theo ngưỡng đã duyệt.

## 10. SQL minh họa kiểm tra mã chưa ánh xạ và đơn vị

Trong kho dữ liệu, không nên viết logic chuẩn hóa dưới dạng \`CASE\` tản mạn ở hàng chục dashboard. Một lớp chuẩn hóa hoặc bảng mapping được kiểm soát sẽ giúp giảm sai lệch giữa các báo cáo.

Ví dụ dưới đây giả định bảng \`rentals_raw\` có \`source_version\`, \`rental_id\`, \`channel_code\`, \`amount_raw\` và một bảng mapping \`channel_map\` với **một dòng hợp lệ** cho mỗi cặp (phiên bản, mã):

~~~sql
-- SQL minh họa cú pháp PostgreSQL. Chỉ dùng mapping APPROVED.
WITH normalized AS (
    SELECT
        r.rental_id,
        r.source_version,
        r.channel_code,
        m.standard_channel,
        CASE
            WHEN r.source_version = 'v1'
                THEN r.amount_raw * 1000
            WHEN r.source_version = 'v2'
                THEN r.amount_raw
            ELSE NULL
        END AS amount_vnd
    FROM rentals_raw AS r
    LEFT JOIN channel_map AS m
        ON m.source_version = r.source_version
       AND m.raw_code = r.channel_code
       AND m.approval_status = 'APPROVED'
)
SELECT
    source_version,
    COUNT(*) AS source_rows,
    COUNT(DISTINCT rental_id) AS distinct_rentals,
    COUNT(*) FILTER (
        WHERE standard_channel IS NULL
    ) AS missing_approved_mapping,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL
    ) AS missing_normalized_amount
FROM normalized
GROUP BY source_version
ORDER BY source_version;
~~~

Truy vấn này dùng để **phát hiện** mã chưa được phê duyệt hoặc phiên bản đơn vị lạ. Nó **chưa** tính KPI giao dịch hoàn tất và thanh toán vì ví dụ chưa đưa điều kiện trạng thái vào; không lấy tổng \`amount_vnd\` của nó làm giá trị của KPI được định nghĩa ở mục 2.

Cần bảo đảm bảng \`channel_map\` không có nhiều dòng \`APPROVED\` trùng khóa. Nếu có **mapping theo thời gian**, phải bổ sung điều kiện \`event_time >= valid_from AND event_time < valid_to\` và xử lý rõ tình huống hai khoảng chồng lấn. Nếu không, phép \`LEFT JOIN\` có thể nhân đôi dòng và làm sai tổng tiền.

## 11. Kiểm tra chéo để tách biến động kinh doanh khỏi lỗi chất lượng dữ liệu

Khi KPI nhảy mạnh ngay sau ngày nâng cấp hệ thống, không nên kết luận ngay sản phẩm tăng trưởng hay nguồn dữ liệu bị lỗi. Hãy so ở các tầng sau:

| Tầng đối chiếu | Cách kiểm tra | Kết quả cần giải thích |
| --- | --- | --- |
| Nguồn thô | Số rental_id, trạng thái, phân phối tiền, mã mới mỗi ngày | Có dữ liệu thiếu/trùng hoặc chuyển schema không? |
| Quy tắc định nghĩa | Số \`DONE\` chưa \`settled\`; tỷ lệ đủ điều kiện | Logic cũ có đếm dư? |
| Đơn vị | Raw median và median sau chuẩn hóa VND | Có đúng hệ số và currency không? |
| Danh mục | Số mã mới, tỷ lệ \`UNMAPPED\`, phân bổ \`organic/paid\` | Phân khúc có bị mất hoặc đổi nhãn? |
| Kỳ chồng lấn | Hai phiên bản xử lý **cùng rental_id** trong thời gian dual-run | Chênh lệch đến từ chuyển đổi hay nghiệp vụ? |
| KPI chuẩn hóa | Count, sum, tỷ lệ theo cohort đã đủ dữ liệu | Thay đổi còn tồn tại sau khi logic nhất quán? |
| Kết quả kinh doanh | Giá trị ròng, chi phí, churn, conversion hoặc dự báo | Có đủ bằng chứng để khuyến nghị thay đổi chiến lược? |

**Đối soát trước–sau theo tháng** chỉ có thể phát hiện dấu hiệu khác thường, vì quy mô và cơ cấu khách cũng thay đổi qua tháng. Muốn kiểm tra hai logic tính có tương đương không, tốt nhất dùng **cùng tập giao dịch** qua hai nhánh tính trong giai đoạn chạy song song, hoặc tập dữ liệu được xác minh thủ công.

### Kiểm tra bridge giữa hai định nghĩa

Một bảng bridge nên giải thích tác động của từng bước chuẩn hóa trên **cùng tập bản ghi**:

~~~text
Số bản ghi nguồn ở phiên bản v2                        6
Loại trạng thái CANCEL                                -1
Loại DONE nhưng chưa settled                           -1
---------------------------------------------------------
Giao dịch đạt KPI                                      4

Giá trị gộp của 4 giao dịch đủ điều kiện (VND)  3.200.000
Trong đó thuộc mã kênh APPROVED                  2.850.000
Trong đó UNMAPPED                                 350.000
Tổng nhóm được báo cáo                          3.200.000
~~~

Một bảng bridge tốt cho phép đi từ kết quả nguồn đến KPI chuẩn mà **không đánh mất số liệu ở những nhóm chưa hoàn tất ánh xạ**.

## 12. Quy tắc ứng phó với từng mức độ lỗi

Không phải thay đổi nào cũng cần chặn tất cả báo cáo. Mức xử lý phụ thuộc vai trò của trường đối với quyết định.

| Mức độ | Tình huống ví dụ | Hành động đề xuất |
| --- | --- | --- |
| **Chặn báo cáo (critical)** | Đơn vị tiền không xác định, KPI trạng thái hoàn tất không thể tái tính, dữ liệu có thể nhân đôi giao dịch | Dừng phát hành KPI bị ảnh hưởng, điều tra và xác minh với owner |
| **Hạn chế phân khúc (high)** | Có mã \`AFFILIATE\` chưa duyệt nhưng KPI tổng vẫn tính đúng | Giữ KPI tổng nếu đạt điều kiện; gắn cờ/chặn kết luận phân khúc theo chính sách |
| **Cảnh báo (medium)** | Tỷ trọng mã mới tăng, mapping đầy đủ nhưng phân phối khác baseline | Điều tra drift và ảnh hưởng dự báo/kiểm định |
| **Theo dõi (low)** | Đổi nhãn hiển thị đã xác minh không đổi nghĩa | Cập nhật từ điển và giám sát sau triển khai |

Ngưỡng cần được định nghĩa **trước khi xem kết quả**. Ví dụ đội dữ liệu có thể yêu cầu **100% mã trạng thái hợp lệ** cho KPI thanh toán vì sai một trường trạng thái có thể làm sai giá trị ghi nhận. Đối với kênh marketing, có thể cho phép \`UNMAPPED\` nhưng bắt buộc hiển thị tỷ lệ và hạn chế so sánh theo kênh. Các mức trên là **ví dụ chính sách**, phải được chủ sở hữu thực tế phê duyệt.

### Khi xác định được lỗi sau khi đã xuất bản

1. Ghi nhận incident: KPI, phiên bản nguồn, kỳ bị ảnh hưởng và dấu hiệu.
2. Khoanh vùng các dashboard, mô hình dự báo, tập huấn luyện hoặc kết quả A/B đã dùng dữ liệu đó.
3. Lưu bản gốc để đối chiếu; sửa logic trong lớp chuẩn hóa có kiểm thử.
4. Nếu có thể, tính lại toàn bộ khoảng thời gian bị ảnh hưởng theo **cùng định nghĩa được duyệt**.
5. Phát hành báo cáo phiên bản mới/đính chính, nêu chênh lệch và nguyên nhân; không sửa âm thầm lịch sử.
6. Thêm kiểm tra tự động hoặc hợp đồng dữ liệu để ngăn lỗi lặp lại.

**Đừng điều chỉnh KPI cho “trông giống xu hướng cũ” nếu không có cơ sở từ dữ liệu.** Mục tiêu là tái lập sự thật đo lường theo định nghĩa rõ ràng.

## 13. Ảnh hưởng tới phân tích giả thuyết, phân khúc và dự báo

Thay đổi định nghĩa, đơn vị và mã có thể làm sai các loại phân tích theo những cách khác nhau.

### Kiểm định giả thuyết và A/B testing

- Nếu logic KPI thay đổi giữa thời gian chạy thử nghiệm, hai nhánh có thể bị đo bằng quy tắc không nhất quán, hoặc số liệu trước/sau không thể so sánh.
- Nếu một nhóm có tỷ lệ sự kiện bị mất theo source version cao hơn nhóm kia, ước lượng tác động có thể lệch.
- Nếu biến phân khúc được mã hóa lại giữa chừng, số lượng nhóm và ý nghĩa nhóm được đem so sánh có thể thay đổi.
- Không nên chỉ “sửa mã SQL, chạy lại và giữ nguyên kết luận” mà chưa rà soát ảnh hưởng tới ước lượng, khoảng tin cậy, thời điểm phân nhóm và quy tắc phân tích đã đăng ký trước.

### Phân khúc

- Gộp \`DIRECT\` và \`SEO\` về \`organic\` có thể hợp lệ nếu phân khúc báo cáo được định nghĩa ở **cấp nhóm kênh**, nhưng đánh mất chi tiết khác biệt giữa hai mã mới.
- Nếu \`AFFILIATE\` bị loại, tỷ trọng các kênh còn lại sẽ phình lên giả tạo.
- Việc cùng tên nhóm \`organic\` qua hai kỳ **chưa bảo đảm quần thể giống nhau**; thay đổi quy tắc phân bổ hoặc cách ghi nguồn thu hút có thể làm nhóm mang nghĩa khác.

### Dự báo

- Mô hình dự báo học chuỗi giá trị cũ (nghìn VND) nhưng nhận dữ liệu mới (VND) có thể dự báo sai nghiêm trọng.
- Mã danh mục mới chưa có trong tập huấn luyện có thể gây lỗi lúc suy luận hoặc bị mã hóa thành nhóm không xác định.
- Nếu target label đổi định nghĩa theo thời gian, đánh giá offline có thể đánh đồng sai khác đo lường với thay đổi hành vi thực.

Với mô hình đã triển khai, lưu **feature schema/version**, bộ mã danh mục, đơn vị và định nghĩa nhãn; giám sát **training–serving skew** và những bước chuyển đổi dữ liệu có thể ảnh hưởng tới dữ liệu đầu vào.

## 14. Mẫu đặc tả thay đổi chất lượng dữ liệu

~~~text
THÔNG TIN THAY ĐỔI
- Data source / owner:
- Version cũ / version mới:
- Ngày thông báo, thời điểm hiệu lực, giai đoạn dual-run:
- Các trường, KPI, dashboard và mô hình bị ảnh hưởng:

ĐỊNH NGHĨA
- Định nghĩa cũ và mới, điều kiện hợp lệ:
- Grain, khóa nghiệp vụ, event time:
- Có đủ thông tin quy đổi lịch sử về cùng KPI không?
- Những kỳ không thể so sánh và lý do:

ĐƠN VỊ
- Unit/currency/scale trước và sau:
- Quy tắc chuyển đổi, làm tròn, xử lý null và giá trị âm:
- Bản ghi đối soát thủ công và ngưỡng kiểm tra:

MÃ DANH MỤC
- Danh sách mã trước và sau:
- Mapping có source_version, valid_from, valid_to:
- Mã UNMAPPED, MISSING và người phê duyệt:
- Quy tắc gộp/tách, không gian nhãn chuẩn:

KIỂM THỬ VÀ PHÁT HÀNH
- Kiểm tra schema, semantic, uniqueness, số lượng, phân phối:
- Bridge reconciliation trên cùng tập bản ghi:
- Ngưỡng PASS/WARN/FAIL và owner xử lý:
- Metric_version, mapping_version, run_id, snapshot:
- Người phê duyệt, ngày phát hành và kế hoạch backfill:
~~~

Bản đặc tả này giúp nhóm dữ liệu, sản phẩm và người dùng báo cáo thống nhất **thế nào là cùng một KPI**. Khi tài liệu thay đổi, phải lưu phiên bản và liên kết đến các lần chạy đã dùng phiên bản đó.

## 15. Bài tập thực hành

### Đề bài

Dùng đúng dữ liệu giả định ở mục 2. KPI yêu cầu giao dịch **đã trả tài sản và thanh toán đủ**, tổng tiền gộp chuẩn hóa về VND. Trong v1, \`COMPLETED\` đã bao hàm cả hai điều kiện. Trong v2, \`DONE\` chỉ chứng minh đã trả; cần thêm \`settled=true\`.

Hãy trả lời:

1. Nếu dùng bộ lọc \`status_code='COMPLETED'\` cho cả v1 và v2, số giao dịch v2 bị báo là bao nhiêu? Sai ở đâu?
2. Nếu xem mọi \`DONE\` là đủ điều kiện ở v2, sẽ đếm **dư bao nhiêu** giao dịch? Bản ghi nào gây sai?
3. Với dữ liệu hợp lệ, số giao dịch và giá trị gộp chuẩn hóa của v1/v2 là bao nhiêu?
4. Nếu coi \`amount_raw\` ở cả hai phiên bản đều là VND, tổng gộp của v1 sai bao nhiêu lần?
5. R206 có nên bị xóa khỏi kết quả tổng do \`AFFILIATE\` chưa map không? Hậu quả số học khi xóa là gì?
6. Nếu thấy giá trị tiền tăng mạnh giữa tháng 6 và tháng 7, có đủ cơ sở khẳng định mô hình kinh doanh tốt hơn hoặc việc nâng cấp gây ra tăng trưởng không?
7. Nếu \`AFFILIATE\` có hiệu lực theo chính sách mới từ 15/07 nhưng mã này trước đó mang ý nghĩa khác, bảng mapping cần thêm những trường nào?

### Tự đối chiếu

1. **0** giao dịch v2 nếu chỉ lọc literal \`COMPLETED\`, vì nguồn mới dùng \`DONE\`; đây là lỗi mã và định nghĩa.
2. Có **5** bản ghi \`DONE\` (R201, R202, R204, R205, R206), trong đó **4** đã thanh toán; đếm dư **1** do R202 chưa \`settled\`.
3. v1: **3 giao dịch**, **1.850.000 VND**; v2: **4 giao dịch**, **3.200.000 VND**.
4. Giá trị v1 là **1.850** ở đơn vị nghìn VND. Nếu bỏ đổi đơn vị, số báo ra 1.850 VND, **thấp hơn đúng 1.000 lần** so với 1.850.000 VND.
5. **Không.** R206 đủ điều kiện KPI tổng; xóa sẽ làm v2 còn **3 giao dịch**, **2.850.000 VND**, mất **350.000 VND** và che giấu vấn đề mapping. Giữ ở \`UNMAPPED\` và gắn cờ phân tích kênh.
6. **Không.** Đây là hai kỳ khác nhau, khác quy mô dữ liệu; trước hết cần đảm bảo cùng định nghĩa, đơn vị, phạm vi, thời gian quan sát, rồi phân tích biến động và thiết kế phù hợp nếu muốn kết luận nhân quả.
7. Cần **source_system, source_version, raw_code, standard_code, valid_from, valid_to_exclusive, mapping_version, approval_status** và nguồn phê duyệt. Không áp một ý nghĩa hiện tại cho toàn bộ lịch sử.

## 16. Checklist trước khi chấp nhận dữ liệu vào phân tích

~~~text
[ ] Có chủ sở hữu nguồn và data contract/metric definition phiên bản rõ.
[ ] Biết ngày hiệu lực của mọi thay đổi và có khả năng nhận diện source version.
[ ] KPI có cùng tử số, mẫu số, grain và thời điểm nghiệp vụ qua các kỳ.
[ ] Trạng thái đã đổi nghĩa được xử lý bằng điều kiện nghiệp vụ thực sự tương đương.
[ ] Đơn vị tiền/thời gian/tỷ lệ được xác nhận và chuyển sang đơn vị chuẩn.
[ ] Giá trị gốc được giữ; conversion rõ và không làm tròn sai.
[ ] Code set và mapping có hiệu lực theo phiên bản/thời gian, không chồng lấn.
[ ] Mã mới, MISSING và UNMAPPED đều có giám sát, không bị xóa im lặng.
[ ] Kiểm tra khóa duy nhất, bản ghi trùng và hệ quả của join 1–n.
[ ] Có các mẫu biên/hợp đồng thật được owner xác nhận để đối soát.
[ ] Bridge giữa source và canonical giải thích đủ các chênh lệch.
[ ] Phân biệt sai lệch phép đo với biến động kinh doanh thực tế.
[ ] Xác định tiêu chí FAIL/WARN/PASS và owner phê duyệt ngoại lệ.
[ ] Lưu source, metric và mapping version kèm run_id/report version.
[ ] Khi cần, backfill có kiểm soát và ghi rõ các kỳ không thể so sánh.
~~~

**Ghi nhớ:** Đánh giá chất lượng dữ liệu cần kiểm tra **ý nghĩa nghiệp vụ, đơn vị đo và mã danh mục**, bên cạnh tính đầy đủ hay đúng kiểu. Với dữ liệu qua nhiều phiên bản, hãy giữ bản gốc, chuẩn hóa bằng quy tắc có hiệu lực, đối soát ở cấp bản ghi và ghi rõ phần chưa ánh xạ. Chỉ khi KPI có định nghĩa nhất quán và giới hạn đo lường minh bạch, phân tích Python/R và khuyến nghị kinh doanh mới đáng tin cậy.
