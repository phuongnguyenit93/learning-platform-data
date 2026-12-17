# Thiết lập chủ sở hữu, phiên bản và quy trình phê duyệt chỉ số

Trong hệ thống **Business Intelligence (BI)**, một KPI chỉ có ích khi mọi bên biết **ai chịu trách nhiệm về định nghĩa**, **công thức nào đang có hiệu lực**, **ai đã phê duyệt** và **báo cáo nào dùng công thức đó**. Một biểu đồ trong Excel, Power BI, Tableau hoặc Looker có thể được xây dựng đúng kỹ thuật nhưng vẫn dẫn tới quyết định sai nếu các nhóm tính “doanh thu thuần”, “đơn hàng hợp lệ” hoặc “khách hàng hoạt động” theo những quy tắc khác nhau.

Bài học thuộc chương **Chỉ số kinh doanh**, tập trung vào quản trị vòng đời của chỉ số: giao quyền sở hữu, quản lý phiên bản định nghĩa, thiết lập cổng phê duyệt, kiểm tra tác động và truyền thông khi thay đổi. Đây là nền tảng cho công việc chuẩn hóa chỉ số, mô hình dữ liệu, thiết kế bảng tính/dashboard, kiểm tra số liệu và vận hành báo cáo cập nhật định kỳ trong phạm vi **BUSINESS_INTELLIGENCE**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **chủ sở hữu nghiệp vụ của chỉ số** với người quản lý dữ liệu, người triển khai kỹ thuật và người sử dụng báo cáo.
2. Viết một bản ghi định nghĩa KPI có công thức, bộ lọc, thời điểm ghi nhận, đơn vị, nguồn dữ liệu, mức chi tiết và điều kiện chất lượng rõ ràng.
3. Quyết định khi nào cần tạo phiên bản mới, phân biệt thay đổi định nghĩa với sửa tài liệu, quản lý hiệu lực và số liệu lịch sử.
4. Thiết kế luồng đề xuất → thẩm định → phê duyệt → kiểm thử → phát hành → giám sát có thể truy vết.
5. Đánh giá tác động thay đổi KPI lên các dashboard và đưa ra thông báo giúp người dùng so sánh đúng số liệu.

## 1. Vì sao KPI cần được quản trị?

Giả sử bộ phận Kinh doanh báo cáo doanh thu tháng là **600 triệu VND**, còn bộ phận Tài chính báo **540 triệu VND**. Không thể kết luận một bên sai chỉ từ hai kết quả. Có thể một bên tính giá trị đơn đã thanh toán, bên kia trừ các khoản hoàn đã xác nhận; cũng có thể kỳ ghi nhận, múi giờ hoặc thời điểm chốt dữ liệu khác nhau.

Nếu không quản trị chỉ số, những tình huống sau có thể xuất hiện:

- Một tên KPI được gán cho nhiều cách tính, dẫn đến các cuộc họp tranh luận về số liệu thay vì quyết định kinh doanh.
- Người phát triển dashboard tự sửa measure khi thấy số không khớp, nhưng không có người nghiệp vụ xác nhận ý nghĩa.
- Công thức thay đổi khiến biểu đồ lịch sử đổi theo, trong khi báo cáo đã gửi trước đó không có dấu vết.
- Chỉ số được tái sử dụng ở nhiều nơi; sửa một mô hình làm sai lệch báo cáo phụ thuộc khác.
- Không ai chịu trách nhiệm giải quyết dữ liệu trễ, trùng hoặc sai quyền truy cập.

Một quy trình quản trị chỉ số tốt trả lời được sáu câu hỏi:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| **Chỉ số là gì?** | Tên, mã định danh ổn định, mục đích, định nghĩa nghiệp vụ |
| **Được tính như thế nào?** | Công thức, tử số/mẫu số, điều kiện lọc, grain, quy tắc thời gian |
| **Dữ liệu đến từ đâu?** | Nguồn chuẩn, lineage, lịch cập nhật, kiểm tra chất lượng |
| **Ai chịu trách nhiệm?** | Chủ sở hữu nghiệp vụ, người quản trị dữ liệu, người triển khai và người phê duyệt |
| **Phiên bản nào hợp lệ?** | Mã phiên bản, hiệu lực, mốc chốt, chính sách hồi tố |
| **Ai đã duyệt và ai đang dùng?** | Hồ sơ phê duyệt, chứng cứ kiểm thử, danh sách báo cáo phụ thuộc |

**Nguyên tắc cốt lõi:** quản trị chỉ số là quản trị **ý nghĩa và khả năng truy vết** của một phép đo. Nơi nhập công thức chỉ là một phần của hệ thống.

## 2. Thiết lập chủ sở hữu và trách nhiệm

### 2.1. Các vai trò tối thiểu

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| **Business Metric Owner** — chủ sở hữu chỉ số | Chịu trách nhiệm cuối cùng về ý nghĩa kinh doanh, phạm vi áp dụng, quyết định sửa định nghĩa và chấp nhận kết quả | Trưởng bộ phận Tài chính sở hữu doanh thu thuần |
| **Data Steward** — người quản trị dữ liệu | Duy trì từ điển, chất lượng, nguồn và lineage; rà soát tính nhất quán và hồ sơ thay đổi | Người phụ trách quản trị dữ liệu bán hàng |
| **BI/Data Engineer/Analyst** — người triển khai | Hiện thực công thức trong mô hình/semantic layer, kiểm thử, đối soát, triển khai, giám sát | Nhóm mô hình hóa Power BI |
| **Approver bổ sung** — người phê duyệt theo phạm vi | Xác nhận thay đổi ảnh hưởng nhiều đơn vị, báo cáo tài chính, quy định hoặc phân quyền | Đại diện Tài chính, bảo mật hoặc chủ dữ liệu liên quan |
| **Metric Consumer** — người dùng chỉ số | Xác nhận tính hữu ích, báo lỗi, đánh giá tác động tới quyết định | Trưởng kinh doanh xem dashboard |

Một người có thể kiêm nhiều vai trò ở nhóm nhỏ, nhưng bản ghi vẫn phải nêu **ai chịu trách nhiệm nghiệp vụ cuối cùng**, ai thực hiện kiểm thử và ai xác nhận phát hành. Với chỉ số trọng yếu, nên có người kiểm tra độc lập với người thay đổi công thức khi nguồn lực cho phép.

**Chủ sở hữu chỉ số không mặc nhiên là chủ sở hữu hệ thống nguồn.** Ví dụ, nhóm IT vận hành hệ thống đơn hàng nhưng không tự quyết định một đơn hoàn tiền phải được ghi vào kỳ kinh doanh nào. Ngược lại, người nghiệp vụ chốt quy tắc ghi nhận nhưng không nên tự bỏ qua quy trình phân quyền hệ thống.

### 2.2. Quy tắc chọn chủ sở hữu

Một chủ sở hữu phù hợp cần có:

1. **Thẩm quyền nghiệp vụ:** có quyền chốt định nghĩa và giải quyết tranh chấp giữa cách tính.
2. **Trách nhiệm đối với quyết định:** hiểu mục đích dùng KPI và hậu quả nếu đo sai.
3. **Khả năng điều phối:** làm việc được với bên cung cấp dữ liệu, BI và các bộ phận sử dụng.
4. **Người thay thế:** có ủy quyền hoặc người dự phòng khi chủ sở hữu vắng mặt.
5. **Cơ chế chuyển giao:** khi đổi tổ chức hoặc vị trí, người mới phải chấp nhận trách nhiệm và được cập nhật trong danh mục.

Nếu KPI liên phòng ban như “lợi nhuận gộp theo kênh”, cần chọn **một chủ sở hữu có thẩm quyền chốt** và những người phê duyệt liên quan. Không giải quyết tranh chấp bằng cách cho hai nhóm cùng sửa một chỉ số dưới cùng tên mà không thống nhất định nghĩa.

### 2.3. Ma trận trách nhiệm RACI minh họa

Quy ước: **R** thực hiện; **A** chịu trách nhiệm cuối cùng đối với công việc; **C** tham vấn; **I** được thông báo. Mỗi hoạt động nên có **một đầu mối A rõ ràng**. Bảng này là ví dụ vận hành, có thể điều chỉnh theo thẩm quyền doanh nghiệp.

| Hoạt động | Metric Owner | Data Steward | BI/Data | Người dùng/chủ báo cáo |
|---|---|---|---|---|
| Đề xuất mục tiêu và định nghĩa KPI | **A/R** | C | C | C |
| Kiểm tra nguồn, lineage, chất lượng | C | **A** | R | I |
| Xây công thức và test kỹ thuật | C | C | **A/R** | I |
| Phê duyệt ý nghĩa nghiệp vụ | **A/R** | C | C | C |
| Triển khai và xác nhận làm mới | C | C | **A/R** | I |
| Xác nhận báo cáo phục vụ quyết định | **A** | C | R | R |
| Duy trì danh mục và lịch sử phiên bản | A | **R** | C | I |

Ở dòng “duy trì danh mục”, chủ sở hữu nghiệp vụ chịu trách nhiệm cuối cùng về việc KPI được quản trị đúng; Data Steward thực hiện cập nhật. Nếu doanh nghiệp có nhóm quản trị danh mục tập trung, nhóm đó có thể là A theo quy chế riêng. **Phê duyệt nghiệp vụ, phê duyệt bảo mật và phê duyệt triển khai** là các cổng riêng; không được coi một chữ ký là đủ cho mọi phạm vi.

## 3. Chuẩn hóa hồ sơ chỉ số trước khi phê duyệt

### 3.1. Những trường bắt buộc nên có

Một bản ghi *metric registry* hoặc *metric dictionary* nên tối thiểu có:

| Nhóm | Trường | Câu hỏi kiểm soát |
|---|---|---|
| Định danh | Metric ID ổn định, tên chính thức, bí danh, miền nghiệp vụ | Các báo cáo có đang nói cùng một chỉ số? |
| Mục đích | Ý nghĩa, câu hỏi quyết định, người dùng chính | Số này được dùng để quyết định điều gì? |
| Logic | Công thức, tử số, mẫu số, phép cộng gộp, quy tắc làm tròn | Có thể tính lại một cách duy nhất không? |
| Phạm vi | Trạng thái, bộ lọc, đơn vị tiền tệ, sản phẩm/kênh/khu vực | Bao gồm và loại trừ những bản ghi nào? |
| Thời gian | Ngày nghiệp vụ, múi giờ, lịch tài chính, kỳ chốt, xử lý dữ liệu trễ | Một sự kiện thuộc kỳ nào? |
| Độ hạt | Grain gốc và grain hiển thị, quy tắc join/dedup | Có nguy cơ nhân đôi hoặc cộng sai không? |
| Nguồn | Bảng/nguồn chuẩn, chủ dữ liệu, lineage | Dữ liệu có thể truy ngược và kiểm chứng không? |
| Chất lượng | Đối soát, ngưỡng sai lệch, độ tươi, hành vi khi nguồn lỗi | Khi nào KPI không đủ tin cậy để dùng? |
| Trách nhiệm | Business Owner, Steward, nhóm triển khai, approver liên quan | Ai xử lý tranh chấp và phê duyệt? |
| Vòng đời | Version ID, trạng thái, ngày phê duyệt, ngày hiệu lực, chính sách lịch sử | Phiên bản nào được dùng vào thời điểm nào? |
| Ảnh hưởng | Báo cáo, mô hình, API, bảng tính tiêu thụ KPI | Đổi định nghĩa ảnh hưởng những đầu ra nào? |
| Kiểm soát | Phân quyền, mức nhạy cảm, liên kết test và bằng chứng phê duyệt | Có đủ điều kiện an toàn để phát hành không? |

**Không áp dụng công thức cộng gộp cho mọi loại KPI.** Doanh thu có thể cộng theo giao dịch sau khi thống nhất kỳ và tiền tệ; tỷ lệ chuyển đổi phải tính từ tổng tử số/tổng mẫu số; số dư cuối ngày không được cộng đơn giản qua các ngày. Hồ sơ cần ghi **quy tắc tổng hợp (aggregation)** của từng chỉ số.

### 3.2. Minh họa một metric card

Đây là ví dụ giả định về một phiên bản chỉ số trong doanh nghiệp thương mại điện tử:

| Trường | Nội dung minh họa |
|---|---|
| Metric ID | **NET_REVENUE** |
| Tên hiển thị | Doanh thu thuần theo kỳ thanh toán |
| Phiên bản | **2.0.0** |
| Mục đích | Theo dõi giá trị thanh toán còn lại sau hoàn tiền để đánh giá hoạt động bán hàng |
| Chủ sở hữu | Trưởng bộ phận Tài chính (vai trò minh họa) |
| Người quản trị dữ liệu | Data Steward đơn hàng |
| Đơn vị | VND |
| Grain nguồn | Một dòng trên mỗi đơn đã từng thanh toán, không trùng Order ID |
| Phạm vi | Các đơn có thanh toán hợp lệ trong kỳ; các khoản hoàn đã xác nhận gắn với chính các đơn này |
| Công thức | Tổng số tiền đã thanh toán **sau giảm giá** của đơn trong kỳ − tổng số tiền hoàn **đã xác nhận tính đến mốc chốt T** cho các đơn thuộc kỳ đó |
| Thời gian | Kỳ theo ngày thanh toán của đơn, múi giờ đã thống nhất; snapshot tại mốc T |
| Ngoại lệ | Hoàn sau mốc T xử lý theo chính sách cập nhật lại kỳ cũ, không tự động đưa vào kỳ phát sinh hoàn |
| Quy tắc gộp | Cộng theo đơn trong cùng một đồng tiền và quy tắc snapshot; không cộng hai snapshot của cùng kỳ |
| Nguồn chuẩn | Dữ liệu thanh toán và hoàn tiền đã đối soát |
| Phụ thuộc | Dashboard doanh thu theo kênh, báo cáo điều hành tháng |
| Trạng thái | Đã phê duyệt, chờ ngày hiệu lực (ví dụ minh họa) |

Công thức mô tả **một cách định nghĩa đã chọn**. Một doanh nghiệp có thể yêu cầu ghi nhận doanh thu theo kỳ giao hàng, theo hóa đơn hoặc phương pháp khác. Khi đó phải **đổi định nghĩa, tên phù hợp và người phê duyệt**; không mặc nhiên sử dụng quy tắc ví dụ cho sổ sách kế toán hoặc nghĩa vụ pháp lý.

## 4. Quản lý phiên bản KPI

### 4.1. Khi nào cần tạo phiên bản mới?

Không sửa lặng lẽ định nghĩa đã được sử dụng trong báo cáo. Hãy lưu **bản định nghĩa bất biến** cho mỗi version, cùng hồ sơ thay đổi và lịch hiệu lực. Có thể tham khảo cách đánh số **MAJOR.MINOR.PATCH**; đây là chính sách do tổ chức tự đặt, không phải chuẩn bắt buộc cho chỉ số kinh doanh.

| Loại thay đổi | Ví dụ | Hành động gợi ý |
|---|---|---|
| **MAJOR** — đổi nghĩa hoặc khả năng so sánh | Đổi tử số/mẫu số, chuyển thời điểm ghi nhận, thêm/trừ hoàn tiền làm số lịch sử thay đổi | Phiên bản 1.x → 2.0; đánh giá toàn bộ báo cáo, phương pháp hồi tố và phê duyệt |
| **MINOR** — mở rộng tương thích | Thêm chiều phân tích “khu vực” nhưng không đổi giá trị tổng đã công bố, sau khi kiểm tra | 2.0 → 2.1; kiểm tra grain, quyền và báo cáo tiêu thụ |
| **PATCH** — sửa tài liệu/triển khai không đổi ý nghĩa | Sửa mô tả, nhãn hiển thị hoặc lỗi kỹ thuật để khớp **định nghĩa đã duyệt** | 2.1 → 2.1.1; lưu bằng chứng kiểm thử và hồ sơ lỗi |

**Lưu ý:** một sửa lỗi kỹ thuật có thể làm thay đổi số liệu đã báo cáo dù công thức nghiệp vụ không đổi. Khi ấy không được xem nhẹ chỉ vì nhãn phiên bản là PATCH: vẫn phải đối soát tác động, đánh dấu *restatement* khi cần và thông báo người dùng. Độ lớn của tác động, yêu cầu kiểm soát và khả năng so sánh quan trọng hơn tên phiên bản.

### 4.2. Phân biệt năm mốc thời gian

Một hồ sơ thay đổi tốt tách riêng:

- **Proposed at:** ngày đề xuất thay đổi.
- **Approved at:** ngày người có thẩm quyền chấp thuận định nghĩa và kế hoạch.
- **Effective from:** ngày/kỳ nghiệp vụ áp dụng định nghĩa mới.
- **Deployed at:** thời điểm giải pháp kỹ thuật được triển khai.
- **As-of data:** thời điểm chốt dữ liệu dùng để tính chỉ số.

Ví dụ, trong một lịch triển khai giả định, công thức được duyệt ngày **05/03**, triển khai kỹ thuật ngày **28/03** và có hiệu lực từ kỳ bắt đầu ngày **01/04** cùng năm. Trong khoảng chờ, hệ thống phải giữ báo cáo chính thức trên phiên bản cũ. **Ngày triển khai sớm không đồng nghĩa ngày hiệu lực sớm.**

Nếu báo cáo được xuất lại sau khi dữ liệu hoàn tiền trễ được nạp thêm, ngay cả khi version vẫn là 2.0.0, giá trị có thể khác do **snapshot/as-of** khác nhau. Bởi vậy cần lưu cả **version định nghĩa** và **mốc dữ liệu** để tái hiện kết quả.

### 4.3. Chính sách lịch sử và tính so sánh

Trước khi phê duyệt thay đổi lớn, phải chốt cách xử lý lịch sử theo phương án 1 hoặc 2 dưới đây; có thể bổ sung phương án 3 để đối soát trong giai đoạn chuyển tiếp:

1. **Chỉ áp dụng từ ngày hiệu lực:** kỳ cũ giữ định nghĩa cũ. Biểu đồ xuyên thời gian phải có dấu mốc thay đổi và cảnh báo không đồng nhất.
2. **Tính lại lịch sử (*backfill/restatement*):** tái tính các kỳ trước bằng công thức mới khi dữ liệu nguồn đủ, lưu bản gốc và dấu vết điều chỉnh.
3. **Chạy song song (*dual run*):** hiển thị v1 và v2 trong một khoảng chuyển tiếp để đối soát, sau đó chốt phiên bản chính thức.

Không ghép các kỳ v1 với các kỳ v2 vào cùng đường xu hướng rồi diễn giải biến động như thay đổi kinh doanh nếu phương pháp đo đã đổi. Khi backfill, cần ghi rõ **phạm vi kỳ được tính lại, nguồn dữ liệu, snapshot, người duyệt và ngày công bố**.

### 4.4. Cách lưu vết phiên bản

Mỗi metric nên có **mã ổn định** và nhiều **bản định nghĩa/version**. Một dòng lịch sử thay đổi có thể chứa:

| Metric ID | Version | Change ID | Trạng thái | Hiệu lực | Lý do và tác động |
|---|---|---|---|---|---|
| NET_REVENUE | 1.0.0 | CHG-001 | Superseded | Trước kỳ hiệu lực mới | Chưa trừ tiền hoàn |
| NET_REVENUE | 2.0.0 | CHG-014 | Approved (chờ hiệu lực) | Từ kỳ M được duyệt | Trừ hoàn tiền theo cohort thanh toán và mốc chốt |
| NET_REVENUE | 2.0.1 | CHG-018 | Draft | Chưa xác định | Sửa tài liệu; chờ kiểm tra không đổi logic |

Trong công cụ hoặc catalog, **không cho hai phiên bản cùng được gắn là mặc định cho cùng phạm vi và thời điểm**. Phải lưu bản định nghĩa, tác giả, các lần duyệt, file kiểm chứng và liên kết báo cáo tiêu thụ. Không xóa version cũ ngay khi đổi version mặc định.

## 5. Thiết kế quy trình phê duyệt chỉ số

Quy trình có thể thực hiện trên công cụ quản lý công việc, hệ thống metadata hoặc bộ biểu mẫu được kiểm soát. Điều quan trọng là **từng cổng có đầu ra rõ ràng**.

### 5.1. Các bước và điều kiện chuyển trạng thái

| Bước | Người chịu trách nhiệm chính | Kết quả cần có trước khi đi tiếp |
|---|---|---|
| **1. Đề xuất (Draft)** | Người yêu cầu, Metric Owner | Mục đích, vấn đề, tên/mã dự kiến, tác động kinh doanh |
| **2. Làm rõ & đăng ký (Under review)** | Metric Owner + Data Steward | Metric card, nguồn, grain, KPI liên quan, mức nhạy cảm |
| **3. Phân tích tác động** | BI/Data + Steward | Danh sách dashboard phụ thuộc, phân loại MAJOR/MINOR/PATCH, cách xử lý lịch sử |
| **4. Thẩm định chất lượng** | BI/Data, người kiểm tra được chỉ định | Kết quả đối soát, test công thức, dữ liệu thiếu/trễ, quyền truy cập |
| **5. Phê duyệt nghiệp vụ & điều kiện liên quan** | Metric Owner, approver bổ sung nếu cần | Phiên bản, ngày hiệu lực, giới hạn áp dụng, hồ sơ phê duyệt |
| **6. Lên lịch và phát hành** | BI/Data/nhóm vận hành | Chốt lịch triển khai, migration, phân quyền, giám sát, rollback |
| **7. Theo dõi và đánh giá** | Owner + Steward + BI | Chỉ số chất lượng, phản hồi người dùng, lỗi, quyết định sửa tiếp hoặc ngừng dùng |

Một luồng trạng thái gợi ý:

~~~mermaid
flowchart TD
    A["Draft: đề xuất"] --> B["Under review: làm rõ"]
    B --> C["Impact assessed: đã đánh giá tác động"]
    C --> D["Validated: kiểm thử đạt"]
    D --> E{"Được phê duyệt?"}
    E -->|Có| F["Approved: định nghĩa được chốt"]
    E -->|Cần sửa| B
    E -->|Không| X["Rejected / Deferred: lưu lý do"]
    F --> G["Scheduled: chờ hiệu lực"]
    G --> H["Active: sử dụng chính thức"]
    H --> I["Superseded / Retired: lưu lịch sử"]
~~~

**Không sửa chữ “Approved” để che việc sửa công thức sau duyệt.** Nếu logic, phạm vi hoặc dữ liệu đổi, phải mở lại phân tích tác động và thẩm định theo mức thay đổi.

### 5.2. Các cổng phê duyệt tách biệt

- **Phê duyệt ngữ nghĩa:** Metric Owner đồng ý KPI thể hiện đúng câu hỏi nghiệp vụ, đơn vị, tử số/mẫu số, kỳ ghi nhận và quy tắc loại trừ.
- **Xác nhận nguồn/chất lượng:** Steward chứng minh nguồn phù hợp, nhất quán, có đối soát và đủ metadata.
- **Xác nhận kỹ thuật:** BI/Data chứng minh công thức hoạt động theo filter, grain, quyền và lịch cập nhật; có test và kế hoạch xử lý lỗi.
- **Xác nhận bổ sung:** đại diện Tài chính, kiểm soát nội bộ, bảo mật hoặc chủ dữ liệu liên quan duyệt trong những trường hợp đã xác định trong chính sách.
- **Quyết định phát hành:** người phụ trách vận hành thực hiện sau khi các cổng bắt buộc đã hoàn tất và đúng ngày hiệu lực.

Nếu thiếu chữ ký hoặc chứng cứ của một cổng bắt buộc, trạng thái phải là **đang chờ**, không suy diễn “im lặng nghĩa là đồng ý”. Ở doanh nghiệp nhỏ, các vai trò có thể gộp, nhưng kết quả và căn cứ phê duyệt vẫn phải truy vết.

### 5.3. Hồ sơ yêu cầu thay đổi (*change request*)

Một change request nên ghi:

1. **Metric ID, version hiện tại, version đề xuất và Change ID** duy nhất.
2. **Lý do**: sai định nghĩa, nhu cầu mới, nguồn thay đổi, lỗi triển khai hay quy định thay đổi.
3. **Before/After**: công thức và cách xử lý trường hợp biên của hai phiên bản.
4. **Ảnh hưởng**: kỳ bị tác động, quy mô sai lệch, báo cáo phụ thuộc, đối tượng ra quyết định.
5. **Phương án lịch sử**: áp dụng từ nay, backfill, chạy song song hoặc công bố điều chỉnh.
6. **Kiểm thử**: bộ dữ liệu mẫu, số liệu đối soát, ngưỡng chấp nhận và người ký duyệt.
7. **Phương án triển khai**: ngày duyệt, ngày hiệu lực, liên kết bản mới, thông báo, rollback.
8. **Kết quả**: quyết định phê duyệt/từ chối, ngày, người quyết định và bằng chứng lưu trữ.

Không đủ thông tin để đánh giá tác động thì có thể chấp nhận **khảo sát thử**; chưa nên cho phép sử dụng như chỉ số chính thức.

## 6. Tình huống minh họa: thay đổi định nghĩa doanh thu thuần

### 6.1. Dữ kiện

Giả sử doanh nghiệp thương mại điện tử có kỳ **M** với các dữ liệu đã đối soát tại **mốc chốt T**:

| Thành phần | Số liệu minh họa |
|---|---:|
| Số đơn từng thanh toán hợp lệ trong kỳ M | **1.200 đơn** |
| Tổng tiền các đơn đã thanh toán sau giảm giá | **600 triệu VND** |
| Tiền hoàn đã xác nhận tính đến T, gắn với đúng các đơn kỳ M | **60 triệu VND** |
| Đồng tiền | VND |
| Quy ước quy gán | Hoàn tiền được gắn về **kỳ thanh toán của đơn gốc** trong ví dụ |

Phiên bản **1.0.0** được ghi nhận trong báo cáo cũ với công thức:

**NET_REVENUE v1 = Tổng tiền đã thanh toán sau giảm giá**, chưa trừ hoàn tiền.

Chủ sở hữu nghiệp vụ yêu cầu phiên bản **2.0.0**:

**NET_REVENUE v2 = Tổng tiền đã thanh toán sau giảm giá − Hoàn tiền đã xác nhận của cùng cohort, tính đến T.**

Dữ liệu là **giả định thực hành**, không nhằm định nghĩa doanh thu kế toán bắt buộc. Không trừ hai lần giảm giá: thành phần 600 triệu đã là số tiền **sau giảm giá**.

### 6.2. Đối soát chênh lệch do thay đổi phương pháp đo

| Đại lượng | Công thức | Kết quả |
|---|---|---:|
| NET_REVENUE v1 | 600 | **600 triệu VND** |
| NET_REVENUE v2 | 600 − 60 | **540 triệu VND** |
| Chênh lệch v2 − v1 | 540 − 600 | **−60 triệu VND** |
| Chênh lệch tương đối so với v1 | −60 ÷ 600 × 100% | **−10%** |

**Không được kết luận doanh thu kinh doanh giảm 10%** từ bảng này. Hai con số đo **cùng kỳ M, cùng dữ liệu nguồn nhưng khác định nghĩa**; chênh lệch 60 triệu là tác động phương pháp tính theo quy ước minh họa.

Nếu dữ liệu hoàn tiền được xác nhận muộn hơn T, kết quả v2 có thể thay đổi ở một snapshot sau. Lúc đó cần biết quy tắc **khóa kỳ, điều chỉnh lịch sử và lưu snapshot**. Không được tự suy rằng toàn bộ thay đổi sau T đều là “lỗi dữ liệu”.

### 6.3. Ai làm gì và cần duyệt những gì?

- **Metric Owner (Tài chính):** xác nhận việc trừ tiền hoàn phù hợp mục tiêu doanh thu của báo cáo; chốt xử lý hoàn tiền trễ và ngày hiệu lực.
- **Data Steward (đơn hàng/thanh toán):** xác minh một khoản hoàn chỉ gắn đúng một đơn, không có hoàn trùng, nguồn hoàn đã xác nhận và thời điểm chốt.
- **BI/Data:** tạo hai công thức chạy song song trên cùng snapshot, đối soát 600/540/60, xác định báo cáo dùng NET_REVENUE, kiểm tra các nhóm kênh/khu vực và chuẩn bị chuyển đổi.
- **Chủ báo cáo/người dùng:** thử các tình huống quyết định, kiểm tra nhãn phiên bản và hiểu lý do số thay đổi.
- **Approver bổ sung nếu quy định nội bộ yêu cầu:** xác nhận tác động đến báo cáo tài chính, phân quyền hoặc báo cáo đã công bố.

Giả sử ba sản phẩm đang dùng chỉ số là **Tổng quan bán hàng**, **Báo cáo kênh** và **KPI họp điều hành**. Trước khi phát hành, cần ghi mỗi sản phẩm dùng version nào, thời điểm đổi, có cần backfill hay không và ai chịu trách nhiệm thông báo.

### 6.4. Kế hoạch chuyển đổi ví dụ

| Giai đoạn | Việc thực hiện | Điều kiện hoàn thành |
|---|---|---|
| Chuẩn bị | Ghi CHG-014, bản định nghĩa v2.0.0, phạm vi cohort và mốc T | Metric Owner chốt nội dung |
| Chạy song song | Cùng nguồn/snapshot tính v1 và v2, lưu bảng chênh lệch theo kỳ, kênh, nhóm đơn | Đối soát theo quy tắc đã duyệt |
| Đánh giá tác động | Kiểm tra ba báo cáo và các bảng xuất, cảnh báo/target phụ thuộc | Có danh sách người dùng và phương án xử lý |
| Phê duyệt | Duyệt nguồn, logic, dữ liệu lịch sử, quyền và lịch hiệu lực | Lưu đủ chứng cứ và chữ ký |
| Phát hành | Đặt v2 làm mặc định **từ kỳ hiệu lực đã chốt**, gắn nhãn; v1 còn truy xuất theo quyền | Không có báo cáo âm thầm trộn version |
| Giám sát | Đối soát lần đầu sau phát hành, xử lý hoàn trễ, theo dõi chênh lệch | Có người nhận cảnh báo và phương án rollback |

**Rollback** trả công cụ về cách tính hoặc phiên bản sử dụng trước khi triển khai để khôi phục khả năng vận hành; nó **không được xóa lịch sử phê duyệt** hay phủ nhận việc đã có số liệu mới công bố. Nếu đã gửi kết quả sai ra ngoài, phải có quy trình đính chính theo chính sách công bố của tổ chức.

## 7. Thực hiện và kiểm soát trong Excel, Power BI, Tableau, Looker

### 7.1. Thiết lập một nguồn định nghĩa chung

Danh mục metadata quản lý bản định nghĩa được phê duyệt. Mô hình dữ liệu và semantic layer hiện thực định nghĩa đó; dashboard và bảng tính **tham chiếu lại** thay vì tự sáng tạo công thức riêng. Có thể triển khai theo nguyên tắc:

~~~mermaid
flowchart TD
    A["Metric Registry: ID, owner, version, hiệu lực, công thức"] --> B["Semantic model / lớp KPI dùng chung"]
    C["Nguồn giao dịch, thanh toán, hoàn tiền"] --> D["Mô hình dữ liệu kiểm thử và đối soát"]
    D --> B
    B --> E["Excel / Power Query"]
    B --> F["Power BI"]
    B --> G["Tableau / Looker"]
    E --> H["Báo cáo và quyết định"]
    F --> H
    G --> H
~~~

Sơ đồ là mô hình thiết kế: không phải nền tảng nào cũng tự đồng bộ với một registry. Nếu dữ liệu được xuất sang Excel để tính riêng, cần quản lý phiên bản **file/mẫu bảng tính** và đối soát phép tính với nguồn chuẩn.

### 7.2. Ví dụ công thức kỹ thuật có điều kiện

Giả sử bảng **Orders** chỉ có **một dòng cho mỗi Order ID** và chứa các trường:

- **PaidPeriod:** kỳ thanh toán của đơn.
- **HasPaid:** 1 nếu đơn đã từng thanh toán hợp lệ, không chuyển về 0 khi đơn được hoàn.
- **PaidAmount:** số tiền thanh toán sau giảm giá, đơn vị VND.
- **RefundConfirmedAsOfT:** tổng khoản hoàn đã xác nhận **đến mốc T**, quy về Order ID, đã khử trùng lặp.

Khi dữ liệu của bảng đã được chốt cùng mốc T, ví dụ Excel tính **v2 của kỳ M**:

~~~excel
=SUMIFS(Orders[PaidAmount],Orders[PaidPeriod],"M",Orders[HasPaid],1)-SUMIFS(Orders[RefundConfirmedAsOfT],Orders[PaidPeriod],"M",Orders[HasPaid],1)
~~~

Với phiên bản Excel có quy ước dấu phân cách khác, cần điều chỉnh dấu theo môi trường. Tên cột và tên bảng chỉ là ví dụ.

Trong Power BI, khi có mô hình đảm bảo **một dòng trên mỗi đơn**, quan hệ ngày thanh toán lọc đúng PaidPeriod và dữ liệu hoàn đã tổng hợp đúng cùng mốc T:

~~~dax
Paid Amount (Cohort) =
    CALCULATE(SUM(Orders[PaidAmount]), Orders[HasPaid] = 1)

Refund Confirmed (Cohort) =
    CALCULATE(SUM(Orders[RefundConfirmedAsOfT]), Orders[HasPaid] = 1)

Net Revenue v2 =
    [Paid Amount (Cohort)] - [Refund Confirmed (Cohort)]
~~~

Các measure này chỉ minh họa phép tính. Nếu dữ liệu hoàn tiền nằm ở **bảng nhiều dòng trên mỗi đơn**, phải chuẩn hóa/join đúng grain trước khi tính hoặc dùng quan hệ và measure phù hợp; không join trực tiếp làm nhân đôi PaidAmount.

Với Tableau hoặc Looker, nên đặt công thức tương đương ở lớp dữ liệu/semantic có quản lý và kiểm tra rằng bộ lọc thời gian, kênh, đơn vị tiền tệ và quyền truy cập không làm thay đổi ý nghĩa chỉ số. **Tên hiển thị của measure không đủ để xác định version**; registry cần lưu mapping đến model, trường tính và bản phát hành thực tế.

### 7.3. Những phép kiểm thử nên chạy trước phê duyệt

| Kiểm thử | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| **Logic nghiệp vụ** | Đơn có/không có hoàn, hoàn một phần/toàn phần được xử lý đúng không? | Ca mẫu có kết quả kỳ vọng |
| **Đối soát nguồn** | Tổng hợp từ fact có khớp hệ thống giao dịch/chốt số không? | Bảng đối soát, quy tắc sai lệch |
| **Grain và join** | Một đơn xuất hiện một lần? Có nhân đôi tiền khi join hoàn không? | Kiểm tra khóa, số dòng trước/sau join |
| **Thời gian và snapshot** | Hoàn sau T có làm thay đổi kỳ đã khóa không? | Dữ liệu thử trước/sau cutoff |
| **Phân đoạn** | Tổng theo kênh/khu vực có khớp tổng chuẩn không? | So sánh từng nhóm và tổng |
| **Trường hợp biên** | Null, tiền âm, loại tiền khác nhau, hoàn vượt tiền đơn được xử lý ra sao? | Quy tắc nghiệp vụ và test mẫu |
| **Phụ thuộc** | Dashboard, xuất Excel, ngưỡng cảnh báo có dùng version mới đúng ngày không? | Danh sách tiêu thụ và kết quả thử |
| **Phân quyền** | Người xem có chỉ nhìn thấy dữ liệu được phép không? | Ma trận kiểm thử theo vai trò |
| **Vận hành** | Làm mới lỗi, nguồn đến muộn hay thiếu bản ghi có được phát hiện? | Cảnh báo, log, người trực xử lý |

Ngưỡng chênh lệch được phép phải do chủ sở hữu chỉ số và người chịu trách nhiệm kiểm soát **quy định theo từng nghiệp vụ**. Không lấy một ngưỡng phần trăm tùy ý để coi mọi số liệu tài chính đều “đủ đúng”.

## 8. Vận hành phê duyệt, thay đổi và sự cố

### 8.1. Họp rà soát có mục đích

Lịch vận hành có thể gồm:

- **Theo yêu cầu:** tiếp nhận KPI mới hoặc thay đổi, cấp Change ID, kiểm tra chủ sở hữu.
- **Mỗi sprint/tuần:** rà soát hồ sơ đang chờ, dữ liệu thiếu, thử nghiệm dual run và tác động tới báo cáo.
- **Trước ngày hiệu lực:** chốt approver, version, kế hoạch phát hành và thông báo.
- **Sau phát hành:** kiểm tra số liệu đầu tiên, dashboard phụ thuộc, nhật ký lỗi và phản hồi.
- **Định kỳ hằng quý hoặc theo nhu cầu:** xem KPI trùng, ít dùng, đổi owner, hết hiệu lực hoặc không còn phù hợp quyết định.

Không cần một hội đồng lớn để duyệt mọi thay đổi nhỏ; nhưng **chủ sở hữu và dấu vết phê duyệt không được biến mất** chỉ vì quyết định được đưa ra nhanh.

### 8.2. Xử lý yêu cầu khẩn cấp và rollback

Khi phát hiện KPI chính thức sai nghiêm trọng:

1. **Gắn cờ** chỉ số/báo cáo bị ảnh hưởng, thông báo chủ sở hữu và người trực vận hành.
2. **Khoanh vùng** version, kỳ, snapshot, báo cáo và quyết định đã dùng số liệu.
3. **Chặn phát hành hoặc ghi chú số chưa tin cậy** khi phù hợp với mức độ ảnh hưởng.
4. **Sửa và đối soát** theo hồ sơ thay đổi khẩn cấp, có người phê duyệt được chỉ định.
5. **Đính chính hoặc rollback** theo quyết định và lưu dấu vết của cả bản cũ, bản sửa và thông báo.

Quy trình khẩn cấp có thể rút ngắn thời gian trao đổi, nhưng cần **ghi lại quyết định, nguyên nhân, bằng chứng kiểm thử và ngày hiệu lực**. Nếu KPI dùng cho báo cáo quản lý hoặc thông tin đã công bố, phải tuân thủ cơ chế đính chính riêng của tổ chức.

### 8.3. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| “Ai làm dashboard thì người đó sở hữu KPI” | Người triển khai tự quyết định định nghĩa nghiệp vụ | Chỉ định Business Metric Owner có thẩm quyền |
| Một KPI có hai owner cùng quyền chốt không rõ ràng | Phê duyệt mâu thuẫn | Một đầu mối A và danh sách bên cần tham vấn/phê duyệt |
| Sửa công thức nhưng không tăng version/lưu change log | Không tái hiện số liệu cũ | Version bất biến và hồ sơ Before/After |
| Gộp ngày phê duyệt với ngày hiệu lực | Dashboard hiển thị sớm hoặc sai kỳ | Tách Approved at, Effective from, Deployed at, As-of |
| Chỉ kiểm tra tổng toàn công ty | Lỗi theo kênh, vùng, ngoại lệ bị bỏ sót | Test theo grain, nhóm, trường hợp biên |
| Cho rằng “sửa lỗi nhỏ” không cần thông báo | Số quá khứ thay đổi âm thầm | Kiểm tra tác động thực tế và lưu điều chỉnh |
| Thay KPI mặc định trong báo cáo cũ mà không gắn nhãn | Người dùng so sánh sai chuỗi thời gian | Quản lý version, backfill và mốc cắt |
| Chỉ viết từ điển KPI, không theo dõi báo cáo phụ thuộc | Sửa một nguồn làm nhiều báo cáo sai | Duy trì lineage và danh sách consumer |
| Phê duyệt bằng tin nhắn không lưu được | Không biết ai duyệt và căn cứ nào | Lưu quyết định, người duyệt, ngày và bằng chứng |

## 9. Bài tập áp dụng

Dùng **duy nhất** các dữ kiện của kỳ M ở mục 6: 1.200 đơn đã từng thanh toán hợp lệ, 600 triệu VND thanh toán sau giảm giá, 60 triệu VND hoàn đã xác nhận cho các đơn đó tính đến T; version cũ chưa trừ hoàn, version mới trừ hoàn theo cohort.

**Câu 1.** Tính v1, v2 và tỷ lệ chênh lệch. Có thể dùng mức chênh lệch để kết luận doanh thu kinh doanh kỳ M giảm hay không? Vì sao?

**Câu 2.** Đề xuất **ít nhất sáu trường metadata** phải có để kết quả KPI được tái hiện sáu tháng sau.

**Câu 3.** Nếu nhóm BI phát hiện cần trừ khoản hoàn và sửa công thức, ai nên quyết định ý nghĩa nghiệp vụ, ai kiểm tra nguồn và ai phát hành thay đổi? Cần những phê duyệt nào?

**Câu 4.** Một dashboard lịch sử đang hiển thị liên tục nhiều kỳ. Nêu **hai cách xử lý hợp lệ** khi chuyển từ v1 sang v2 và một rủi ro nếu trộn hai version.

**Câu 5.** Nếu sau ngày T có hoàn tiền mới liên quan tới đơn kỳ M, người phân tích nên làm gì trước khi sửa số kỳ M?

### Gợi ý tự đối chiếu

1. v1 = **600 triệu**, v2 = **540 triệu**, chênh **−60 triệu** hay **−10% so với v1**. Đây là khác biệt **định nghĩa đo lường cùng kỳ**, không chứng minh hoạt động kinh doanh giảm 10%.
2. Ví dụ: Metric ID, Version ID, công thức, grain, bộ lọc/trạng thái, kỳ theo ngày thanh toán, múi giờ, mốc dữ liệu T, nguồn, người phê duyệt, ngày hiệu lực, cách xử lý hoàn muộn, lineage và báo cáo tiêu thụ.
3. **Metric Owner** chốt ý nghĩa và phê duyệt nghiệp vụ; **Data Steward** xác nhận nguồn, chất lượng; **BI/Data** hiện thực, kiểm thử và phát hành theo quyền. Phê duyệt bổ sung theo quy định đối với báo cáo tài chính, dữ liệu nhạy cảm hoặc nhiều đơn vị.
4. Có thể **giữ v1 cho kỳ cũ và gắn mốc cắt**, hoặc **backfill kỳ cũ bằng v2 và lưu v1**; cũng có thể dual run để đối soát. Trộn version không gắn nhãn gây nhận định sai về xu hướng.
5. Kiểm tra **chính sách khóa kỳ và restatement**, xem khoản hoàn có hợp lệ và đã xác nhận không, xác định snapshot mới, đánh giá báo cáo bị ảnh hưởng, xin phê duyệt khi cần rồi mới tính lại và công bố.

### Checklist trước khi cho phép một KPI hoạt động chính thức

- [ ] Chỉ số có **Metric ID**, tên, ý nghĩa kinh doanh và mục tiêu sử dụng rõ ràng.
- [ ] Có **một chủ sở hữu nghiệp vụ chịu trách nhiệm cuối cùng**, Data Steward và người thay thế.
- [ ] Công thức, đơn vị, phạm vi, grain, bộ lọc, quy tắc thời gian và tổng hợp được ghi đầy đủ.
- [ ] Đã xác nhận nguồn chính thức, lineage, quyền truy cập và điều kiện chất lượng.
- [ ] Version, ngày phê duyệt, ngày hiệu lực, ngày triển khai và snapshot được phân biệt.
- [ ] Tác động thay đổi tới **lịch sử và tất cả báo cáo phụ thuộc** đã được đánh giá.
- [ ] Có kết quả đối soát, test trường hợp biên và bằng chứng phê duyệt.
- [ ] Kế hoạch phát hành, thông báo người dùng, giám sát và rollback đã xác định.
- [ ] Phiên bản cũ và lịch sử thay đổi được lưu để có thể truy vết.

**Ghi nhớ:** Một KPI đáng tin không chỉ có công thức đúng. Nó cần **người chịu trách nhiệm về ý nghĩa, phiên bản có thể tái hiện và quy trình phê duyệt có bằng chứng**. Nhờ vậy, số liệu trong các công cụ BI phục vụ quyết định nhất quán ngay cả khi nguồn dữ liệu, nhu cầu kinh doanh và đội ngũ thay đổi.
