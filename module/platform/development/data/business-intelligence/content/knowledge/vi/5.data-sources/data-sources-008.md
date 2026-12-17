# Lựa chọn nguồn dữ liệu chính thức khi tồn tại nhiều phiên bản

> **Chương:** Nguồn dữ liệu  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, xây dựng mô hình dữ liệu, kiểm tra số liệu và vận hành bảng tính, dashboard trên Excel, Power BI, Tableau hoặc Looker.

Một chỉ số “doanh thu tháng 11” có thể xuất hiện ở hệ thống bán hàng, báo cáo kế toán, kho dữ liệu, dashboard Power BI và nhiều tệp Excel cùng mang tên “final”. Nếu các con số khác nhau, việc chọn tệp mới nhất hoặc bảng có số lớn nhất có thể dẫn tới quyết định sai. **Nguồn dữ liệu chính thức** phải được xác định theo mục đích sử dụng, quyền sở hữu nghiệp vụ, định nghĩa chỉ số, thời điểm chốt số và bằng chứng đối soát.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **hệ thống ghi nhận gốc**, **nguồn dữ liệu dùng chung đã kiểm định** và **báo cáo/phiên bản được công nhận là chính thức**.
2. Xác định nguyên nhân số liệu không khớp giữa các hệ thống, tệp và lần làm mới.
3. Đánh giá nguồn bằng tiêu chí có thể kiểm chứng; xác định các điều kiện bắt buộc trước khi chấm điểm ưu tiên.
4. Lập quy tắc chọn một phiên bản chính thức cho **từng KPI, phạm vi, kỳ và mục đích**; xử lý khi phiên bản mới chưa được duyệt.
5. Lưu dấu vết nguồn, phiên bản, công thức, thời điểm cập nhật, quyết định phê duyệt và phép đối soát để tái lập báo cáo.
6. Thiết kế quy trình chuyển phiên bản và kiểm tra để Excel, Power BI, Tableau, Looker sử dụng nhất quán.

## 2. “Nguồn chính thức” thực sự có nghĩa gì?

Trong BI cần phân biệt các khái niệm có liên quan nhưng không đồng nhất:

| Khái niệm | Vai trò | Ví dụ minh họa |
|---|---|---|
| **Hệ thống ghi nhận gốc** (*system of record*) | Hệ thống có trách nhiệm ghi nhận và quản lý một loại sự kiện/thực thể theo quy trình nghiệp vụ | ERP ghi nhận hóa đơn; CRM quản lý thông tin khách hàng và lịch sử chăm sóc |
| **Nguồn dữ liệu chuẩn hóa/được chứng nhận** (*curated/certified dataset*) | Dữ liệu đã được làm sạch, nối, định nghĩa khóa, kiểm tra chất lượng và cấp quyền để tái sử dụng | Bảng `fact_sales` trong kho dữ liệu dùng chung |
| **Lớp chỉ số/semantic layer** | Quy định cách tính KPI, quan hệ, bộ lọc và đơn vị dùng thống nhất ở các công cụ | Measure `Net Revenue` đã được chủ KPI phê duyệt |
| **Bản số liệu chính thức** (*approved snapshot/release*) | Một phiên bản cụ thể đã được đối soát, duyệt cho một kỳ và mục đích xác định | Doanh thu tháng 11 đã khóa sổ để dùng trong họp điều hành |
| **Bản phân tích nháp/bản sao** | Dùng để khám phá, thử công thức hoặc phân phối; chưa có thẩm quyền thay số liệu chính thức | File Excel “Sales_final_v7.xlsx” do nhân viên tự chỉnh |

Một báo cáo chính thức thường được tạo **từ nhiều hệ thống gốc**: doanh thu từ ERP, danh mục cửa hàng từ hệ thống quản trị và khoản điều chỉnh từ kế toán. Vì vậy, “một nguồn sự thật duy nhất” (*single source of truth*) nên được hiểu là **một định nghĩa và một tuyến dữ liệu được công nhận cho từng chỉ số/đối tượng**, chứ không nhất thiết chỉ là **một tệp hay một cơ sở dữ liệu vật lý**.

Ví dụ, trạng thái đơn hàng có thể lấy từ ERP; thông tin phân vùng khách hàng có thể lấy từ CRM. Điều quan trọng là ai sở hữu từng trường, quy tắc nối và tính ưu tiên khi dữ liệu xung đột đã được ghi rõ.

**Quy tắc cốt lõi:** *“Chính thức” là một trạng thái được quản trị và có hiệu lực theo phạm vi, không phải một thuộc tính suy ra từ tên tệp, ngày sửa gần nhất hay vẻ ngoài của dashboard.*

## 3. Vì sao nhiều phiên bản không khớp nhau?

Sự khác nhau có thể là lỗi, nhưng cũng có thể do báo cáo đang trả lời **hai câu hỏi khác nhau**.

| Nhóm nguyên nhân | Tình huống cụ thể | Cách làm rõ |
|---|---|---|
| **Khác định nghĩa** | “Doanh thu” trong CRM gồm đơn đặt, kế toán chỉ tính đơn đủ điều kiện ghi nhận | So công thức, trạng thái, thuế, giảm giá, hoàn tiền, loại trừ và đơn vị |
| **Khác thời điểm chụp dữ liệu** | Dashboard làm mới 07:00, kho dữ liệu đã có hoàn tiền cập nhật lúc 10:00 | So `snapshot_at`, thời điểm cập nhật thành công và dữ liệu phát sinh muộn |
| **Khác kỳ ghi nhận** | Một đơn được đặt cuối tháng nhưng hoàn tất đầu tháng sau | So cột ngày dùng cho kỳ và múi giờ |
| **Khác cấp chi tiết** | Báo cáo trên từng đơn, bảng khác nối một đơn với nhiều dòng sản phẩm | Xác nhận mức hạt (*grain*), khóa và nguy cơ nhân bản sau JOIN |
| **Khác phạm vi lọc/quyền** | Quản lý vùng chỉ xem 8 cửa hàng, tài chính xem cả 12 cửa hàng | Ghi lại bộ lọc, phạm vi được cấp quyền, loại cửa hàng và trạng thái |
| **Khác quy tắc lịch sử** | Kế toán đã khóa tháng, báo cáo tác nghiệp tiếp tục cập nhật các giao dịch hoàn tiền muộn | Phân biệt số chốt sổ với số vận hành hiện tại; quy tắc điều chỉnh sau chốt |
| **Khác cách làm tròn/đơn vị** | Một file tính VND, bản trình bày làm tròn đến triệu; bản khác gồm VAT | So số gốc chưa làm tròn, tỷ lệ quy đổi và cách tính thuế |
| **Thao tác thủ công** | Excel tự thêm dòng điều chỉnh, công thức bị thay hoặc liên kết ngoài đã cũ | Kiểm tra công thức, lịch sử sửa, chủ sở hữu và bằng chứng điều chỉnh |
| **Lỗi kỹ thuật** | Tải thiếu bản ghi, refresh lỗi một phần, JOIN nhiều-nhiều, trùng ID | Kiểm tra log pipeline, số dòng, khóa, tổng đối soát và kiểm thử dữ liệu |

Không thể kết luận “bản nào sai” chỉ từ việc hai số khác nhau. Trước hết phải đối chiếu **cùng kỳ, cùng KPI, cùng mức hạt, cùng snapshot hoặc quy tắc đóng sổ, cùng phạm vi lọc và cùng đơn vị**.

### 3.1. Phân biệt bốn loại thời điểm

- **Thời điểm nghiệp vụ** (*event/effective time*): giao dịch xảy ra hoặc có hiệu lực khi nào.
- **Thời điểm hệ thống nhận bản ghi** (*ingestion/recorded time*): dữ liệu được ghi hoặc tải vào hệ thống khi nào.
- **Thời điểm làm mới** (*refresh/snapshot time*): bộ dữ liệu báo cáo được chụp hoặc xử lý xong khi nào.
- **Thời điểm phê duyệt** (*approval/release time*): ai công nhận số liệu nào cho một kỳ, vào lúc nào.

Ví dụ, một đơn được hoàn tất ngày 30/11 nhưng hoàn tiền được nhận ngày 03/12. Báo cáo chụp 01/12 và bản chốt ngày 06/12 có thể khác nhau. Việc cập nhật dữ liệu ngày 07/12 **không tự động** có nghĩa bản cập nhật ấy được phép thay bản tháng 11 đã phê duyệt.

## 4. Đơn vị của quyết định chọn nguồn

Không nên hỏi chung “Công ty dùng ERP hay Excel là nguồn chuẩn?”. Hãy viết quyết định dưới dạng:

> **Đối với [KPI/trường dữ liệu], trong [phạm vi và kỳ], phục vụ [mục đích báo cáo], sử dụng [nguồn logic và phiên bản], theo [định nghĩa], với [chủ sở hữu và thẩm quyền phê duyệt].**

Một quyết định nguồn tốt cần xác định:

1. **Đối tượng:** đơn hàng, khách hàng, tồn kho, doanh thu thuần hay tỷ lệ chuyển đổi.
2. **Mục đích:** báo cáo điều hành đã chốt, phân tích vận hành gần thời gian thực hay thử nghiệm chiến dịch.
3. **Phạm vi:** đơn vị kinh doanh, cửa hàng, quốc gia, loại giao dịch, phân quyền và đơn vị tiền.
4. **Kỳ và mốc thời gian:** tháng kế toán, ngày giao dịch, ngày hoàn tất, múi giờ và ngày khóa sổ.
5. **Định nghĩa:** công thức KPI, quy tắc loại trừ, xử lý null, hoàn/điều chỉnh và chuẩn hóa ID.
6. **Phiên bản:** mã phát hành hoặc snapshot có thể tái lập, trạng thái phê duyệt và thời điểm hiệu lực.
7. **Trách nhiệm:** ai sở hữu ý nghĩa nghiệp vụ, ai vận hành nguồn, ai ký duyệt, ai xử lý sự cố.

Hai KPI cùng nằm trên một dashboard có thể dùng hai tuyến dữ liệu được công nhận khác nhau. Ngược lại, một KPI đưa lên ba công cụ nên dùng **cùng định nghĩa và phiên bản đã duyệt** nếu cùng mục đích, kỳ và phạm vi.

## 5. Đánh giá nguồn: điều kiện bắt buộc trước, tiêu chí ưu tiên sau

### 5.1. Điều kiện loại trừ

Một ứng viên không nên được chọn làm nguồn chính thức cho báo cáo quan trọng nếu:

- Không xác định được **người sở hữu** và thẩm quyền xác nhận KPI.
- Không chứng minh được **nguồn gốc (lineage)**, định nghĩa, phạm vi hoặc phiên bản đã dùng.
- Chưa đáp ứng quy tắc **bảo mật/quyền truy cập** đối với người đọc và đường xuất dữ liệu.
- Có lỗi dữ liệu nghiêm trọng chưa xử lý: bản ghi trùng, thiếu kỳ, sai khóa, hoặc đối soát thất bại vượt ngưỡng được duyệt.
- Mức hạt, kỳ ghi nhận hoặc đơn vị đo **không phù hợp** với câu hỏi kinh doanh.
- Chưa được phê duyệt, trong khi chính sách yêu cầu **bản đã chốt/đã ký**.

Nếu ứng viên chưa đạt điều kiện bắt buộc, cần sửa dữ liệu, giới hạn mục đích dùng hoặc tạm dừng phát hành. Không dùng điểm số về tốc độ hay tiện lợi để bỏ qua quyền truy cập hoặc kết quả đối soát không đạt.

### 5.2. Ma trận đánh giá giữa các ứng viên hợp lệ

Khi nhiều nguồn cùng đáp ứng điều kiện bắt buộc, có thể đánh giá theo bảng:

| Tiêu chí | Câu hỏi kiểm tra | Bằng chứng nên có |
|---|---|---|
| **Thẩm quyền nghiệp vụ** | Chủ KPI có công nhận nguồn này cho đúng mục đích và kỳ không? | Tài liệu phê duyệt, quyết định đóng sổ |
| **Độ đúng và khả năng đối soát** | Có khớp sổ, hệ thống gốc hoặc nguồn kiểm chứng độc lập trong ngưỡng cho phép? | Kết quả đối soát, biên bản giải trình chênh lệch |
| **Tính đầy đủ** | Bao phủ mọi đơn vị, giao dịch và kỳ cần báo cáo? | Số bản ghi theo nguồn/kỳ, tỷ lệ thiếu dữ liệu |
| **Độ mới phù hợp** | Cập nhật có đáp ứng SLA của báo cáo? | `last_successful_refresh`, lịch xử lý, cảnh báo |
| **Khả năng truy vết** | Có tái lập được con số và công thức từ phiên bản đã dùng? | Snapshot ID, mã pipeline, phiên bản logic KPI |
| **Khả năng quản trị** | Có quyền, kiểm toán truy cập và quy trình đổi phiên bản? | Ma trận quyền, lịch sử phát hành, chính sách lưu trữ |
| **Ổn định khi vận hành** | Có giám sát lỗi, người hỗ trợ và quy trình khôi phục? | Log pipeline, cam kết hỗ trợ, phương án dự phòng |

Có thể cho điểm có trọng số nếu tổ chức cần so sánh minh bạch, nhưng **điểm chỉ giúp ghi lại lý do lựa chọn**, không thay trách nhiệm phê duyệt. Ví dụ báo cáo tài chính ưu tiên tính có thẩm quyền và khả năng kiểm toán hơn độ trễ vài phút; dashboard vận hành trong ngày có thể ưu tiên tốc độ nhưng vẫn phải ghi rõ dữ liệu **tạm thời/chưa chốt**.

## 6. Ví dụ: bốn phiên bản doanh thu cùng tháng

Giả sử doanh nghiệp có hai cửa hàng **CH-BAC** và **CH-NAM**. Ban điều hành cần số **doanh thu thuần tháng 11/2026 đã khóa sổ**; bộ phận vận hành lại muốn theo dõi dữ liệu mới nhất hằng ngày.

Định nghĩa doanh thu thuần **riêng cho ví dụ** (VND, chưa VAT, chỉ đơn hoàn tất):

\[
\text{Doanh thu thuần}=\text{Tiền hàng hợp lệ}-\text{Giảm giá}-\text{Hoàn tiền theo quy tắc chốt sổ}
\]

Các phiên bản được tìm thấy:

| Ứng viên | Trạng thái & thời điểm | Doanh thu thuần tháng 11 | Đặc điểm |
|---|---|---:|---|
| **S1 — Xuất ERP tác nghiệp** | Snapshot 02/12/2026 07:00, chưa chốt | **1.090.000.000** | Dữ liệu hợp lệ ở thời điểm chụp; chưa có đầy đủ hoàn tiền đến kỳ khóa sổ |
| **S2 — Bản chốt tài chính** | Snapshot khóa ngày 05/12/2026, được chủ KPI duyệt ngày 06/12/2026 | **1.070.000.000** | Có bảng đối soát, ghi nhận hoàn tiền đầy đủ theo chính sách khóa tháng |
| **S3 — Dashboard Power BI** | Lần làm mới cuối 02/12/2026 08:00, chưa đổi dataset | **1.090.000.000** | Cùng logic với S1 nhưng bản sao đã cũ đối với mục đích số chốt |
| **S4 — Excel “Revenue_final_v7”** | Chỉnh sửa thủ công ngày 07/12/2026, chưa được phê duyệt | **1.068.000.000** | Trừ thêm 2.000.000 nhưng thiếu chứng từ và người duyệt |

Tại snapshot S1, đối soát theo quy ước ví dụ cho kết quả:

| Thành phần | S1: snapshot sớm | S2: bản chốt đã duyệt |
|---|---:|---:|
| Tiền hàng hợp lệ | 1.200.000.000 | 1.200.000.000 |
| Giảm giá | 100.000.000 | 100.000.000 |
| Hoàn tiền đã ghi nhận theo mốc snapshot | 10.000.000 | 30.000.000 |
| **Doanh thu thuần** | **1.090.000.000** | **1.070.000.000** |

Chênh lệch **20.000.000 VND** giữa S1 và S2 là khoản hoàn tiền bổ sung được ghi nhận trước thời điểm khóa số, **không phải chứng cứ S1 bị lỗi ở thời điểm xuất**. Đối soát báo cáo S2 theo cửa hàng:

| Cửa hàng | Doanh thu thuần bản S2 |
|---|---:|
| CH-BAC | 650.000.000 |
| CH-NAM | 420.000.000 |
| **Tổng toàn hệ thống** | **1.070.000.000** |

### 6.1. Quyết định chọn nguồn theo mục đích

**Cho báo cáo doanh thu tháng 11 đã khóa sổ:** chọn **S2**, vì có thẩm quyền tài chính phê duyệt, công thức được xác nhận, snapshot khóa rõ ràng và đối soát tới từng cửa hàng. S4 dù sửa ngày gần nhất và mang chữ “final” **không thể thay S2** khi chưa giải thích và phê duyệt khoản 2.000.000.

**Cho giám sát tác nghiệp:** tuyến ERP hiện tại (được kiểm tra chất lượng) có thể là nguồn phù hợp; nhưng phải ghi **dữ liệu tạm thời**, thời điểm làm mới và quy tắc điều chỉnh. Không thay KPI tháng 11 đã khóa trên báo cáo điều hành bằng dữ liệu ERP cập nhật tự động sau ngày 06/12 nếu chính sách chưa cho phép.

**Nếu S2 bị phát hiện sai:** người phụ trách cần mở sự cố, đối chiếu nguyên nhân, đề nghị bản **S2 phiên bản 2** và xin phê duyệt lại. Báo cáo phải giữ lịch sử phiên bản 1 đã được công bố; không sửa âm thầm rồi xóa dấu vết số cũ.

### 6.2. Bảng đối chiếu chênh lệch

Nên ghi chênh lệch theo cùng kỳ và phạm vi:

| Cặp đối chiếu | Chênh lệch có dấu (nguồn đầu − S2) | Kết luận điều tra |
|---|---:|---|
| S1 − S2 | +20.000.000 VND | Hoàn tiền ghi nhận sau snapshot S1 nhưng trước khi khóa S2 |
| S3 − S2 | +20.000.000 VND | Dashboard còn dùng dữ liệu gần S1; cần cập nhật nguồn cho báo cáo số chốt |
| S4 − S2 | −2.000.000 VND | Điều chỉnh thủ công chưa có chứng từ duyệt; chưa chấp nhận |

Không được tự “sửa” chênh lệch bằng cách cộng/trừ một số cố định trong measure mà không có **quy tắc điều chỉnh được kiểm soát**. Điều đó làm mất khả năng giải thích ở cấp giao dịch và có thể gây sai khi số liệu nguồn thay đổi.

## 7. Quy trình lựa chọn và công nhận một phiên bản

### Bước 1 — Tạo danh mục ứng viên

Liệt kê hệ thống nguồn, kho dữ liệu, bộ dữ liệu đã chứng nhận, bảng tính thủ công và báo cáo dùng lại. Với từng ứng viên, ghi tên logic, đường dẫn/ID, chủ sở hữu, phạm vi, mức hạt, kỳ, đơn vị và bản snapshot. **Không đánh đồng** các bản sao trình bày với hệ thống ghi nhận gốc.

### Bước 2 — Chuẩn hóa điều kiện so sánh

Đưa các bản về **cùng định nghĩa, cùng bộ lọc, cùng kỳ, cùng múi giờ và cùng đơn vị tiền**. Ví dụ, không so “giá trị đơn đặt chưa VAT” với “doanh thu đơn hoàn tất đã trừ hoàn tiền” và kết luận một hệ thống bị mất 20 triệu.

### Bước 3 — Kiểm tra nguồn gốc và chất lượng

Lần theo tuyến dữ liệu từ trường nguồn, quy tắc chuyển đổi, dữ liệu tham chiếu, phép nối tới chỉ số và báo cáo. Kiểm tra bản ghi trùng, thiếu, thay đổi trạng thái, dữ liệu đến muộn và chất lượng từng lần tải. Nguồn không có lineage đáng tin cậy cần được khoanh vùng và làm rõ.

### Bước 4 — Đối soát và giải thích sai khác

Đối soát với hệ thống có thẩm quyền hoặc snapshot được công nhận, **đến cấp đủ nhỏ để định vị nguyên nhân**: cửa hàng, ngày, loại giao dịch, trạng thái, nhóm hoàn tiền. Lưu cả tổng trước/sau đối soát và danh sách sai khác chưa giải quyết.

### Bước 5 — Chốt quy tắc ưu tiên

Viết một quy tắc rõ ràng cho từng mục đích:

| Bối cảnh | Quy tắc chọn có thể áp dụng |
|---|---|
| Báo cáo tài chính tháng đã khóa | Sử dụng snapshot **APPROVED** cho đúng kỳ, đúng chính sách chốt và phiên bản hiệu lực được phê duyệt |
| Theo dõi đơn hàng trong ngày | Sử dụng bộ dữ liệu ERP/warehouse vận hành đã kiểm tra, với `last_successful_refresh` trong ngưỡng yêu cầu |
| Thông tin khách hàng | Dùng hệ thống được chỉ định là nguồn gốc cho từng trường; xử lý xung đột theo chủ sở hữu trường và thời điểm hiệu lực |
| Phân tích thử nghiệm | Có thể dùng dữ liệu nháp trong phạm vi được cấp, nhưng phải gắn **DRAFT/EXPERIMENTAL** và không trình bày là chính thức |

**Không dùng một câu “luôn lấy bản mới nhất” cho mọi trường hợp.** Bản mới nhất có thể chưa kiểm tra; bản cũ hơn đã phê duyệt có thể đúng cho báo cáo đóng sổ. Nếu hai phiên bản đều được duyệt, quy tắc phải chỉ ra **phiên bản nào đang có hiệu lực** và cách xử lý khi hiệu lực trùng nhau.

### Bước 6 — Phê duyệt, công bố và kiểm soát thay đổi

Chủ sở hữu KPI/nguồn xác nhận quyết định; đội BI gắn nhãn chứng nhận cho bộ dữ liệu và sử dụng nó trong báo cáo chính thức. Ghi lịch sử phát hành, người duyệt, ngày hiệu lực, những báo cáo phụ thuộc và nơi báo lỗi. Khi có bản thay thế, triển khai thử, đối soát lại rồi mới chuyển người dùng sang bản mới.

## 8. Hồ sơ quyết định nguồn (*source decision record*)

Tài liệu dưới đây là **mẫu** để nhóm BI dùng khi có nhiều bản cạnh tranh:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Mã quyết định | `SRC-DEC-2026-011` |
| Câu hỏi | Bản nào là doanh thu thuần chính thức tháng 11/2026 cho họp điều hành? |
| Phạm vi | Hai cửa hàng CH-BAC, CH-NAM; VND chưa VAT; kỳ 01–30/11/2026 theo giờ Việt Nam |
| Chỉ số | `KPI-NET-REV`; tiền hàng hợp lệ − giảm giá − hoàn tiền theo chính sách khóa |
| Nguồn được chọn | `finance_monthly_close`, snapshot `CLOSE-2026-11-V1` (ví dụ) |
| Trạng thái | `APPROVED`; ngày khóa 05/12/2026; ngày duyệt 06/12/2026 |
| Người chịu trách nhiệm | Chủ KPI thuộc tài chính; nhóm BI phụ trách phát hành và giám sát |
| Kết quả đối soát | 1.070.000.000 VND; CH-BAC 650.000.000; CH-NAM 420.000.000 |
| Chênh lệch với bản khác | S1/S3 +20.000.000 do snapshot sớm; S4 −2.000.000 chưa được duyệt |
| Quy tắc thay thế | Chỉ đổi khi có phiên bản mới đã kiểm định và được chủ KPI phê duyệt |
| Người dùng được phép | Theo vai trò và phạm vi của báo cáo điều hành |
| Điểm còn mở | Điều chỉnh −2.000.000 trong S4 phải được chứng minh hoặc loại khỏi báo cáo chính thức |

Khi triển khai thật, cần thêm **liên kết tới bằng chứng đối soát, định nghĩa KPI đã duyệt, ID phiên bản dữ liệu, lịch sử thay đổi và người ký**. Không lưu tên tệp thay cho ID phiên bản nếu người dùng có thể ghi đè tệp đó.

## 9. Tổ chức đường đi dữ liệu và phiên bản để báo cáo tái lập được

Một tuyến dữ liệu được quản trị có thể hình dung:

~~~text
ERP / CRM / Kế toán (hệ thống ghi nhận gốc)
                  |
          Ingestion + lưu dấu mốc
                  |
         Kiểm tra dữ liệu nguồn
                  |
       Mô hình dữ liệu đã chuẩn hóa
                  |
       Quy tắc KPI + phân quyền
                  |
         Đối soát với chủ KPI
                  |
      Snapshot/release được duyệt
            /            \
    Excel báo cáo     Power BI / Tableau / Looker
    chính thức        cùng bộ chỉ số đã công nhận
~~~

### 9.1. Metadata nên lưu cho mỗi lần phát hành

| Nhóm metadata | Ví dụ |
|---|---|
| **Danh tính nguồn** | `source_system`, `dataset_id`, `table_id`, tên kết nối |
| **Kỳ và thời điểm** | `period_start`, `period_end`, `timezone`, `snapshot_at_utc` |
| **Phiên bản** | `release_id`, `schema_version`, `metric_definition_version` |
| **Chất lượng** | Tổng số dòng, số khóa trùng, tình trạng kiểm thử, kết quả đối soát |
| **Quản trị** | `owner`, `approver`, `approved_at`, `status`, ngày có hiệu lực |
| **Vận hành** | Lần làm mới thành công, SLA, địa điểm lưu bằng chứng và kênh báo lỗi |

Cần phân biệt **phiên bản dữ liệu** (snapshot mới), **phiên bản cấu trúc** (thêm/đổi kiểu trường) và **phiên bản định nghĩa KPI** (đổi công thức). Hai lần chạy cùng ngày có thể tạo ra hai snapshot khác nhau; giữ mỗi giá trị `updated_at` của tệp chưa đủ để tái lập báo cáo.

### 9.2. Mẫu kiểm tra dữ liệu trước khi gắn nhãn chính thức

Giả sử nguồn đơn hàng dùng một dòng/đơn, `order_id` duy nhất và `net_vnd` là giá trị đã được tính theo quy tắc KPI. Có thể kiểm tra tổng theo cửa hàng:

~~~sql
-- Minh họa; cần thay tên bảng, bộ lọc và kỳ theo đặc tả thực tế.
SELECT
    store_id,
    COUNT(*) AS order_rows,
    COUNT(DISTINCT order_id) AS unique_orders,
    SUM(net_vnd) AS net_vnd
FROM curated_completed_orders
WHERE completed_at_utc >= :period_start_utc
  AND completed_at_utc < :period_end_utc
  AND snapshot_id = :snapshot_id
GROUP BY store_id;
~~~

Nếu `order_rows <> unique_orders` ở mức mà mỗi đơn phải xuất hiện đúng một lần, kiểm tra khóa trùng trước khi phát hành. Để đối soát tiền, so `SUM(net_vnd)` theo đúng đơn vị và tập bản ghi với tổng nguồn được phê duyệt; nếu lệch, mở sai khác tới giao dịch gốc. Câu truy vấn chỉ minh họa **đối soát số liệu**, chưa bao gồm điều kiện bảo mật theo người dùng và không được coi là logic phân quyền của dashboard.

### 9.3. Chuyển nguồn mà không làm đổi số âm thầm

Khi thay nguồn cũ bằng nguồn mới:

1. **Chạy song song có kiểm soát** trên cùng kỳ, bộ lọc và snapshot/cutoff tương đương; lập báo cáo sai khác theo KPI và chiều phân tích.
2. Kiểm tra **mức hạt và khóa**; xác nhận nguồn mới không tăng số dòng do quan hệ nhiều-nhiều.
3. Kiểm tra **ngữ nghĩa**: công thức, trường hợp ngoại lệ, thời điểm ghi nhận và xử lý lịch sử.
4. Chạy lại các kiểm tra **quyền xem/xuất**, lọc theo vai trò và dữ liệu nhạy cảm.
5. Yêu cầu chủ sở hữu KPI **phê duyệt chênh lệch còn lại** hoặc sửa lỗi trước khi chuyển.
6. Chuyển sang phiên bản mới có ID và ngày hiệu lực; lưu bản cũ để tái lập số đã công bố theo chính sách lưu trữ.
7. Theo dõi lỗi làm mới, độ trễ và sai khác sau chuyển; nếu cần quay lại bản cũ phải có phương án đã chuẩn bị và được kiểm soát.

**Không cộng hai nguồn như hai tập độc lập** chỉ vì hai nguồn có cấu trúc tương tự. Nếu cả ERP và kho dữ liệu đều chứa cùng đơn hàng thì việc UNION rồi SUM có thể nhân đôi doanh thu; cần khóa định danh và quy tắc hợp nhất chính xác.

## 10. Khi nguồn chính thức gặp sự cố hoặc có xung đột

### 10.1. Nguồn được duyệt chưa cập nhật kịp

Hiển thị **thời điểm làm mới cuối** và trạng thái “chậm dữ liệu”; căn cứ mức ảnh hưởng mà tạm ngừng báo cáo hoặc công bố rõ phiên bản cũ còn hiệu lực. Việc tự động chuyển sang một bảng chưa duyệt vì “tươi hơn” có thể làm KPI thay đổi mà không ai kiểm tra. Chỉ dùng nguồn dự phòng khi nó đã được **phê duyệt sẵn cho tình huống dự phòng** và có điều kiện chuyển rõ ràng.

### 10.2. Hai nguồn cùng nhận là chính thức

Kiểm tra xem chúng có phục vụ **cùng KPI, kỳ, mục đích và phạm vi** không. Nếu có, tập hợp hồ sơ phê duyệt, hiệu lực và kết quả đối soát; yêu cầu người có thẩm quyền xác định nguồn ưu tiên. Nếu chưa thể giải quyết, đánh dấu tranh chấp, không công bố một số chưa được xác minh thành số chính thức.

### 10.3. Giao dịch phát sinh muộn hoặc dữ liệu lịch sử bị sửa

Cần chốt một trong các chính sách do nghiệp vụ phê duyệt, chẳng hạn:

- **Giữ phiên bản đã đóng sổ:** các thay đổi đến muộn được xử lý bằng quy trình điều chỉnh hoặc ghi nhận ở kỳ sau.
- **Cho phép tái phát hành:** tạo phiên bản chính thức mới có giải trình chênh lệch, duyệt lại và thông báo báo cáo bị ảnh hưởng.

Mỗi lựa chọn có hệ quả đối với đối chiếu kỳ trước và khả năng so sánh xu hướng. Không áp dụng một chính sách ngầm cho tất cả KPI.

### 10.4. Trường dữ liệu mâu thuẫn giữa các hệ thống

Ví dụ địa chỉ khách hàng trong CRM và địa chỉ giao hàng trong hệ thống đơn không trùng nhau. Trước khi ghi đè, xác định đây có phải **cùng trường về ngữ nghĩa** không: địa chỉ liên hệ hiện tại khác địa chỉ nhận hàng của một đơn lịch sử. Nếu thực sự cùng trường, cần xác định chủ sở hữu theo thuộc tính, thời điểm hiệu lực, độ tin cậy và cách xử lý trùng ID. Cách chọn nguồn nên phù hợp với **câu hỏi nghiệp vụ của từng trường**, không ưu tiên mù quáng cả hệ thống.

## 11. Áp dụng vào Excel, Power BI, Tableau và Looker

| Công cụ | Cách sử dụng nguồn được công nhận | Rủi ro cần kiểm tra |
|---|---|---|
| **Excel** | Kết nối Power Query/bảng dữ liệu chuẩn, hoặc dùng bản xuất có `release_id`; ghi nguồn và thời điểm cập nhật trên sheet báo cáo | Bản sao gửi qua email, công thức chỉnh tay, liên kết ngoài cũ, tệp trùng tên “final” |
| **Power BI** | Xây báo cáo từ semantic model dùng chung có KPI đã duyệt; công bố đúng workspace và quyền người xem | Báo cáo sao chép measure riêng, refresh thất bại, RLS không áp dụng đủ tới quyền xuất |
| **Tableau** | Dùng published data source đã được quản lý/chứng nhận và định nghĩa chỉ số nhất quán | Workbook dùng extract cũ, người dùng thay calculated field hoặc chọn nguồn không được chứng nhận |
| **Looker** | Quản lý logic mô hình trong LookML, chọn Explore/measure được kiểm định và nguồn kết nối phù hợp | Đổi logic giữa các phiên bản, fanout khi join, quyền truy cập và báo cáo dùng trường không được công nhận |

**Nhãn “certified” của một sản phẩm không thay thế phê duyệt nghiệp vụ.** Cần có quy định cụ thể: ai có quyền đánh dấu nguồn chuẩn, bằng chứng nào bắt buộc, và khi nào nhãn đó bị thu hồi. Chứng nhận cấp kỹ thuật chỉ có ý nghĩa khi liên kết với quyền sở hữu chỉ số và quy trình đối soát thực tế.

Một dashboard lý tưởng nên giúp người xem kiểm tra ít nhất: **tên KPI, kỳ, đơn vị, thời điểm dữ liệu, trạng thái chính thức/tạm thời và kênh xem định nghĩa nguồn**. Các thành phần này giúp người dùng biết mình có đang so sánh hai con số tương đương hay không.

## 12. Kiểm thử tiêu chí chấp nhận cho lựa chọn nguồn

Giả sử chính sách minh họa ở mục 6 đã được chấp thuận. Dưới đây là các **tiêu chí có thể kiểm tra**:

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Mở báo cáo **điều hành đã chốt**, chọn kỳ 11/2026 và cả hai cửa hàng. | Hiển thị doanh thu thuần **1.070.000.000 VND** từ snapshot `CLOSE-2026-11-V1`; trạng thái `APPROVED`. |
| **AC-02** | Xem chi tiết báo cáo chính thức theo cửa hàng trong cùng snapshot. | CH-BAC **650.000.000**, CH-NAM **420.000.000**; tổng bằng **1.070.000.000 VND**. |
| **AC-03** | So số xuất ERP ngày 02/12 với bản chốt. | Phát hiện chênh lệch **+20.000.000 VND**; hồ sơ chỉ ra khoản hoàn tiền bổ sung, không tự sửa measure bằng số bù cố định. |
| **AC-04** | Tải lên bản Excel S4 có ngày sửa gần nhất nhưng không có phê duyệt. | Không tự chuyển bản chính thức sang **1.068.000.000 VND**; bản S4 vẫn ở trạng thái `DRAFT/UNAPPROVED`. |
| **AC-05** | Tạo bản S2 mới nhưng chưa có phê duyệt hợp lệ. | Báo cáo đã chốt tiếp tục tham chiếu bản `APPROVED` đang có hiệu lực; bản mới không được phát hành là chính thức. |
| **AC-06** | Bản cập nhật mới đã đối soát, phê duyệt và có mã phát hành riêng. | Báo cáo chuyển theo **ngày hiệu lực được chốt**; người dùng có thể truy xuất hai phiên bản và lý do thay đổi. |
| **AC-07** | Giả lập refresh của nguồn hiện tại bị lỗi hoặc quá ngưỡng độ mới được quy định. | Hiển thị cảnh báo/trạng thái đúng; không tự dùng nguồn chưa được phê duyệt. |
| **AC-08** | Quản lý chỉ có quyền CH-BAC mở báo cáo và xuất dữ liệu. | Chỉ nhận dữ liệu thuộc CH-BAC, kể cả KPI tổng và đường xuất; không thấy dữ liệu CH-NAM. |
| **AC-09** | Cố đưa hai nguồn có cùng `order_id` vào bảng hợp nhất rồi tổng doanh thu. | Phát hiện trùng/đếm lại theo quy tắc đã duyệt; không nhân đôi doanh thu vì hai bản sao của cùng đơn. |
| **AC-10** | Truy tìm số liệu một kỳ đã công bố trước khi thay nguồn. | Tái lập được kết quả dựa trên **snapshot ID, phiên bản định nghĩa KPI, bộ lọc, nguồn và bằng chứng phê duyệt** đã lưu. |

Khi lưu kết quả kiểm tra, đính kèm **đầu vào, phiên bản, người thử, thời điểm, đáp án độc lập, kết quả thực tế, PASS/FAIL/BLOCKED và bằng chứng**. Với báo cáo quan trọng, thất bại ở AC-04, AC-05, AC-08 hoặc AC-10 là rủi ro quản trị, dù con số tổng nhìn có vẻ hợp lý.

## 13. Bài tập vận dụng: lựa chọn nguồn cho hai nhu cầu khác nhau

**Tình huống giả lập độc lập:** Chuỗi bán lẻ C có ba nguồn cho KPI “số đơn hoàn tất” tháng 10/2026:

| Nguồn | Phiên bản | Tổng đơn hoàn tất | Điều kiện |
|---|---|---:|---|
| **A — ERP** | Snapshot ngày 02/11 | **8.400** | Dữ liệu vận hành sớm; có thể nhận trạng thái điều chỉnh muộn |
| **B — Warehouse** | Snapshot ngày 04/11 | **8.360** | Đã loại 40 đơn sau khi phát hiện trạng thái hoàn tất bị hủy hợp lệ; có kiểm tra chất lượng và được chủ KPI phê duyệt ngày 05/11 |
| **C — Excel nhóm kinh doanh** | Sửa ngày 06/11 | **8.390** | Cộng lại 30 đơn vì “tháng trước thường cao hơn”, không có giải trình hoặc phê duyệt |

Ban điều hành cần báo cáo **số đơn chính thức tháng 10** để họp; bộ phận chăm sóc khách hàng cần xem **trạng thái đơn mới nhất theo từng đơn** để xử lý yêu cầu vào ngày làm việc.

**Yêu cầu:**

1. Chọn nguồn cho báo cáo đã chốt tháng 10. Nêu **ba bằng chứng** giúp bảo vệ lựa chọn.
2. Chọn tuyến nguồn phù hợp cho bộ phận chăm sóc khách hàng và giải thích vì sao không chỉ dùng bảng tổng đã chốt.
3. Tính chênh lệch A − B, C − B và viết câu hỏi cần đặt ra với người quản lý Excel C.
4. Viết một quyết định nguồn ngắn gồm KPI, kỳ, mục đích, phiên bản, trạng thái, người phê duyệt và cách thay thế bản đang dùng.
5. Đề xuất hai tiêu chí chấp nhận để phát hiện việc người dùng lấy nhầm bản C cho báo cáo điều hành.

### Gợi ý tự đối chiếu

- Với **báo cáo đã chốt**, B là ứng viên phù hợp theo dữ kiện: có định nghĩa đã kiểm tra, loại 40 đơn theo nguyên nhân rõ và được chủ KPI phê duyệt. C không được chọn chỉ vì ngày sửa sau cùng.
- Với **xử lý từng đơn đang hoạt động**, nên dùng tuyến ERP cập nhật phù hợp, có kiểm tra trạng thái hiện tại và quyền truy cập; số tổng khóa kỳ không đủ chi tiết và có thể đã quá cũ cho tác nghiệp. Nếu ERP có lỗi chưa xử lý, phải khoanh vùng và đối soát.
- **A − B = +40 đơn**; **C − B = +30 đơn**. Cần hỏi C lấy 30 đơn từ đâu, có mã đơn và chứng cứ nghiệp vụ không, trùng 40 đơn đã loại hay là trường hợp khác, ai đã duyệt thay đổi.
- Một AC tối thiểu: báo cáo điều hành tháng 10 hiện **8.360 đơn** và thể hiện mã snapshot đã duyệt của B. Một AC khác: file C sửa ngày 06/11 dù mới hơn **không thể tự thay nguồn** khi chưa qua đối soát và phê duyệt.

## 14. Checklist trước khi công bố nguồn chính thức

- [ ] Đã xác định **KPI/trường, mục đích, kỳ, phạm vi và đơn vị** mà quyết định áp dụng?
- [ ] Đã phân biệt hệ thống gốc, bộ dữ liệu chuẩn, bản báo cáo phát hành và bản sao nháp?
- [ ] Đã nêu mức hạt, khóa, quy tắc thời gian và công thức KPI được chấp thuận?
- [ ] Đã biết ai là **chủ sở hữu**, ai đối soát, ai phê duyệt và ai xử lý lỗi?
- [ ] Có bằng chứng kiểm tra **độ đầy đủ, trùng lặp, chất lượng, đối soát** với nguồn phù hợp?
- [ ] Có `snapshot_id/release_id`, phiên bản công thức và dấu thời gian cần thiết để tái lập?
- [ ] Đã xác định trạng thái `DRAFT`/`APPROVED`/`SUPERSEDED` và ngày hiệu lực?
- [ ] Đã thử quyền xem, quyền xuất, phạm vi cửa hàng và thông tin nhạy cảm?
- [ ] Đã giải thích sai khác với các ứng viên khác; không chọn tệp chỉ vì tên “final”?
- [ ] Có quy tắc chuyển nguồn, xử lý dữ liệu đến muộn và dự phòng khi bản chính thức chậm?
- [ ] Đã chạy các tiêu chí nghiệm thu và lưu bằng chứng trước khi xuất bản dashboard?

Một nguồn được xem là chính thức khi **đúng cho câu hỏi kinh doanh, có thẩm quyền xác nhận, được kiểm định và có thể truy vết**. Tốc độ cập nhật, số lượng bản sao hay tên công cụ không đủ để quyết định. Quản trị phiên bản tốt giúp doanh nghiệp giải thích **con số nào đã được dùng để ra quyết định vào thời điểm nào, vì sao và ai chịu trách nhiệm**, kể cả sau khi nguồn dữ liệu được thay đổi.
