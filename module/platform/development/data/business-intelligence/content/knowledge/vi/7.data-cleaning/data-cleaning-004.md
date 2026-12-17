# Xử lý dữ liệu thiếu và phân biệt thiếu thực tế với lỗi thu thập

## 1. Vì sao “không có dữ liệu” là một câu hỏi nghiệp vụ?

Trong hệ thống **Business Intelligence (BI)**, một ô trống, một bản ghi vắng mặt và giá trị **0** có thể dẫn tới ba kết luận hoàn toàn khác nhau. Khi một cửa hàng không xuất hiện trong bảng doanh thu, người quản lý có thể hiểu rằng cửa hàng không bán được hàng, trong khi nguyên nhân thực tế là tệp POS chưa gửi tới hoặc pipeline bị lỗi chuyển kiểu. Nếu dashboard tự thay chỗ trống bằng 0, quyết định phân bổ hàng, đánh giá nhân viên hoặc chạy khuyến mại có thể sai.

Ngược lại, **không phát sinh giao dịch là dữ kiện có thật** nếu có bằng chứng nguồn đã hoàn tất thu thập. Một cửa hàng mở bán cả ngày, hệ thống POS có tín hiệu hoạt động và báo cáo cuối ngày xác nhận **0 đơn hàng** có thể được ghi nhận doanh thu bằng 0. Cửa hàng đóng theo kế hoạch không thuộc phạm vi so sánh doanh thu của cửa hàng đang hoạt động; để trống ở trường hợp này có thể là **không áp dụng**, không phải lỗi.

Bài học thuộc chương **Làm sạch dữ liệu** của học phần **BUSINESS_INTELLIGENCE**, tập trung vào xác định nguyên nhân dữ liệu thiếu trước khi sửa, loại hoặc điền giá trị. Các nguyên tắc áp dụng khi chuẩn bị bảng tính, mô hình dữ liệu, dashboard và lịch cập nhật báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**.

Sau bài này, người học có thể:

- Phân biệt **giá trị NULL**, chuỗi rỗng, số 0, bản ghi không xuất hiện, dữ liệu chưa đến và trường không áp dụng.
- Xác định **tập bản ghi được kỳ vọng** để đo thiếu dữ liệu đúng mẫu số.
- Truy vết sự thiếu hụt từ nguồn, khâu thu nhận, biến đổi, phép nối cho tới báo cáo.
- Chọn chính sách **giữ thiếu, khôi phục từ nguồn, đánh dấu ngoại lệ, loại khỏi KPI hoặc điền giá trị** có căn cứ.
- Đặt kiểm tra, ngưỡng, quyền phê duyệt và cách hiển thị để không biến lỗi thu thập thành “sự thật” trên dashboard.

## 2. Sáu biểu hiện dễ bị nhầm là một loại dữ liệu thiếu

| Biểu hiện | Ví dụ trong báo cáo | Có thể kết luận điều gì? | Điều cần xác minh |
|---|---|---|---|
| **Giá trị NULL** | `customer_age = NULL` | Chưa biết giá trị hoặc trường không được cung cấp | Trường này bắt buộc? Nguồn có ghi? Có phải không áp dụng? |
| **Chuỗi rỗng/khoảng trắng** | `store_code = ""` hoặc `"   "` | Nguồn có ô nhưng không có mã có ích | Quy tắc nhập liệu, chuyển đổi và chuẩn hóa khoảng trắng |
| **Giá trị 0** | `orders_count = 0` | Có thể là số đo bằng 0 **nếu đã được xác nhận** | Nguồn có báo cáo cuối kỳ, đầy đủ cửa hàng/kênh không? |
| **Không có hàng dữ liệu** | Không xuất hiện dòng của ngày D, cửa hàng A | Chưa đủ căn cứ để nói doanh thu bằng 0 | Cửa hàng có mở? File/API đủ? Có phát sinh giao dịch? |
| **Không áp dụng** (*not applicable*) | Cửa hàng nghỉ theo lịch, khảo sát không hỏi câu tiếp theo | Đối tượng hoặc trường nằm ngoài phạm vi áp dụng | Quy tắc lịch hoạt động và logic biểu mẫu đã được duyệt |
| **Chưa sẵn sàng / lỗi kỹ thuật** | Dữ liệu ngày D chưa qua làm sạch vì API lỗi hoặc parse thất bại | Kết quả hiện tại chưa đáng tin cậy | Batch, thời gian nguồn chốt, log và bảng ngoại lệ |

Các biểu hiện có thể đồng thời xuất hiện. Ví dụ, một trường mã cửa hàng rỗng ở nguồn; trong bảng fact đã chuẩn hóa nó trở thành `NULL`; sau đó phép nối với bảng cửa hàng không tìm thấy vùng; cuối cùng biểu đồ hiển thị “(Blank)”. Muốn sửa đúng phải bắt đầu từ **nguyên nhân gốc**, không chỉ từ nhãn “(Blank)” ở cuối.

**Nguyên tắc đầu tiên:** *Thiếu dữ liệu* chưa đồng nghĩa *giá trị bằng 0*; *không có dòng* chưa đồng nghĩa *không có hoạt động*.

## 3. Phân loại nguyên nhân: thiếu thực tế hay lỗi thu thập?

Trong vận hành BI, nên phân loại theo **tình trạng nghiệp vụ** và **tình trạng dữ liệu** thay vì gom tất cả thành `missing`.

### 3.1. Không phát sinh có xác nhận (*confirmed zero*)

Cửa hàng mở theo lịch nhưng không có đơn bán trong kỳ. Nếu hệ thống gửi **bản xác nhận kết thúc kỳ**, tổng đơn = 0, dữ liệu nguồn/heartbeat được ghi nhận đầy đủ và không có lỗi nạp, có thể tạo dòng tổng hợp doanh thu **0 VND**. Điều kiện xác nhận phải đáp ứng cả những nguồn cần thiết để tính KPI; POS đầy đủ nhưng kênh website bị thiếu vẫn chưa đủ để khẳng định tổng doanh thu bằng 0.

### 3.2. Không áp dụng (*structural missing / not applicable*)

Trường `return_reason` không áp dụng cho đơn chưa từng hoàn hàng; một cửa hàng chưa khai trương không nằm trong tập cửa hàng hoạt động của kỳ. Có thể biểu diễn trạng thái **N/A** hoặc bỏ khỏi mẫu số đo hoạt động, tùy KPI. Không biến N/A thành 0 trong chỉ số mà 0 có ý nghĩa riêng.

### 3.3. Chưa được ghi nhận hoặc không được cung cấp (*unknown / not reported*)

Khách hàng không cung cấp độ tuổi, nhân viên chưa nhập phân khúc khách, hoặc người trả lời khảo sát bỏ qua câu hỏi. Giá trị có thể thực sự tồn tại ngoài đời nhưng **hệ thống chưa biết**. Cần phân biệt “không hỏi”, “đã hỏi nhưng không trả lời”, “từ chối tiết lộ” nếu nghiệp vụ và chính sách quyền riêng tư cần phân biệt. Không suy đoán thuộc tính cá nhân từ dữ liệu khác khi không có cơ sở và quyền xử lý phù hợp.

### 3.4. Mất dữ liệu trong quá trình thu thập (*collection failure*)

Thiếu một file ngày, API chỉ trả trang đầu, mạng lỗi giữa chừng, connector thiếu quyền, tệp đẩy trễ hoặc nguồn đang bảo trì. Đây là lỗi **trước hoặc tại khâu ingest**. Hành động ưu tiên là thu thập lại và đối soát với nguồn, không ước lượng doanh thu để lấp vào.

### 3.5. Mất dữ liệu trong quá trình xử lý (*processing / integration failure*)

Nguồn đã có bản ghi nhưng lớp chuẩn không còn thấy vì lỗi parse số, đổi kiểu, lọc trạng thái sai, khử trùng quá mức, dùng `INNER JOIN` loại dòng không tìm được dimension hoặc mapping mã cửa hàng thiếu. Đây là lỗi **pipeline/mô hình**, không phải hiện tượng nghiệp vụ không phát sinh.

### 3.6. Dữ liệu đến muộn hoặc số liệu chưa chốt (*late-arriving / pending*)

Đơn phát sinh ngày D nhưng API chỉ đồng bộ vào D+1; hoàn tiền được phê duyệt sau ngày bán; nguồn chốt lúc 09:00 trong khi báo cáo đòi dữ liệu lúc 08:00. Phải hiển thị **độ trễ và trạng thái chờ**, đồng thời có chính sách cập nhật lại kỳ cũ khi dữ liệu tới. Không xem số liệu lúc 08:00 là đầy đủ chỉ vì một job đã chạy xong.

| Phân loại đề xuất | Bản chất | Cách ứng xử ban đầu |
|---|---|---|
| `CONFIRMED_ZERO` | Có bằng chứng nguồn hoàn tất và không có sự kiện trong phạm vi | Hiển thị 0 với chú thích nếu cần |
| `NOT_APPLICABLE` | Không thuộc đối tượng/phạm vi áp dụng | Không tính vào mẫu số liên quan |
| `UNKNOWN` | Thiếu thông tin nghiệp vụ, chưa có bằng chứng thay thế | Giữ thiếu, ghi nguyên nhân, yêu cầu chủ dữ liệu làm rõ |
| `SOURCE_MISSING` | Thiếu file, API, partition hoặc đơn vị nguồn cần có | Cảnh báo và nạp lại |
| `PROCESSING_ERROR` | Bản ghi ở raw nhưng lỗi chuyển đổi/join/kiểm tra | Quarantine, sửa quy tắc, chạy lại |
| `PENDING_LATE` | Nguồn chưa đến thời điểm chốt hoặc bản ghi đến muộn | Hiển thị tạm/chưa chốt, theo lịch bổ sung |

Các mã trên là **quy ước thực hành minh họa**. Doanh nghiệp có thể dùng tên khác, nhưng phải giữ ý nghĩa nhất quán và có người duyệt.

## 4. Xác định “đáng lẽ phải có dữ liệu gì” trước khi tính tỷ lệ thiếu

Không thể chỉ đếm `NULL` trong các dòng đã nhận để đo **mức bao phủ nguồn**. Nếu toàn bộ tệp của một cửa hàng không đến, cửa hàng đó không có dòng nào để đếm `NULL`.

Trước hết cần xác định **grain của tập kỳ vọng** (*expected population*):

- Doanh thu theo ngày/cửa hàng: một cặp **ngày kinh doanh × cửa hàng có lịch hoạt động**.
- Báo cáo theo kênh: một cặp **ngày × cửa hàng × kênh được triển khai**, nếu nguồn thực sự có thể cung cấp tín hiệu đầy đủ ở grain đó.
- Khảo sát: người trả lời **đủ điều kiện** × câu hỏi **được hiển thị theo logic biểu mẫu**.
- Giao hàng: đơn hoặc kiện **đến hạn được giao**, thay vì toàn bộ đơn hàng từ trước đến nay.

Sau đó tạo một **bảng kỳ vọng** từ danh mục cửa hàng có ngày hiệu lực, lịch mở bán, danh sách kênh hoặc dữ liệu đăng ký khảo sát. Ghép trái (*left join*) tập kỳ vọng với bản ghi nguồn, control totals và kết quả pipeline để phát hiện:

1. Đơn vị thuộc phạm vi nhưng **không thấy tín hiệu đã nhận dữ liệu**.
2. Đơn vị có dữ liệu nguồn nhưng **bản ghi chuẩn bị thiếu/loại lỗi**.
3. Đơn vị có dữ liệu đã kiểm tra đầy đủ và doanh thu bằng 0.
4. Đơn vị **không thuộc phạm vi** trong kỳ.

Một dòng tổng hợp “không có đơn” chỉ được tạo thành số 0 khi **đã có bằng chứng phiên nguồn/kỳ được đóng đầy đủ**. Nếu POS không gửi dòng giao dịch khi không có bán, có thể bổ sung *control file*, báo cáo kết sổ với số đơn bằng 0, tín hiệu heartbeat hoặc xác nhận vận hành; sự vắng mặt của dòng bán riêng lẻ chưa đủ.

### Ví dụ chọn mẫu số đúng

Một ngày có 5 cửa hàng trong danh mục, nhưng chỉ **4 cửa hàng dự kiến mở bán**; cửa hàng thứ năm nghỉ theo kế hoạch. Có bằng chứng đầy đủ cho 2/4 cửa hàng mở. **Tỷ lệ bao phủ đầy đủ = 2 / 4 = 50%**, không phải 2/5. Đồng thời, nếu có 32 dòng nguồn của các cửa hàng đã gửi và 30 dòng được chấp nhận, **tỷ lệ chấp nhận bản ghi trong phần nguồn đã nhận = 30 / 32 = 93,75%**. Hai tỷ lệ đo hai việc khác nhau; tỷ lệ 93,75% không chứng minh 93,75% doanh thu toàn hệ thống đã được thu thập.

## 5. Phương pháp điều tra theo chuỗi nguồn → dashboard

Khi một chỉ số bị trống, điều tra theo thứ tự từ đầu vào đến đầu ra để xác định chính xác **bước làm mất dữ liệu**.

```mermaid
flowchart TD
    A[Đơn vị / kỳ đáng lẽ có dữ liệu?] --> B{Có thuộc phạm vi?}
    B -->|Không| C[NOT_APPLICABLE]
    B -->|Có| D{Nguồn đã chốt và có control?}
    D -->|Chưa| E[SOURCE_MISSING hoặc PENDING_LATE]
    D -->|Rồi| F{Control xác nhận không có giao dịch?}
    F -->|Có| G[CONFIRMED_ZERO]
    F -->|Không| H{Raw nhận đủ theo control?}
    H -->|Không| I[Lỗi ingest, phân trang, file, CDC]
    H -->|Có| J{Staging / curated giữ đủ?}
    J -->|Không| K[Lỗi parse, mapping, filter, dedupe, join]
    J -->|Có| L{Semantic / dashboard đúng bộ lọc?}
    L -->|Không| M[Lỗi measure, quyền, refresh, bộ lọc]
    L -->|Có| N[Kiểm tra kỳ và định nghĩa KPI]
```

Checklist truy vết chi tiết:

| Điểm kiểm tra | Câu hỏi cần chứng minh | Bằng chứng nên lưu |
|---|---|---|
| **Phạm vi nghiệp vụ** | Đối tượng có hoạt động? Kênh áp dụng? Ngày hiệu lực? | Lịch mở/đóng cửa hàng, danh mục hiệu lực, kỳ kinh doanh |
| **Nguồn** | Có chốt kỳ? Tổng dòng/tổng tiền là bao nhiêu? | Control totals, timestamp chốt, watermark, nguồn xác nhận |
| **Ingestion** | Đã nhận đủ tệp/trang API/bản ghi thay đổi? | `batch_id`, số tệp, số trang, checksum, số dòng raw |
| **Staging** | Có lỗi parse, cắt chuỗi, chuyển kiểu, trạng thái lạ? | Nhật ký chuyển đổi, số dòng và tiền ở quarantine |
| **Curated** | Có bị loại do khóa thiếu, join sai, khử trùng sai? | Số dòng trước/sau, danh sách khóa lỗi, kiểm tra quan hệ |
| **Semantic** | KPI loại trừ gì, dữ liệu đã chốt chưa? | Phiên bản từ điển KPI, bảng đối soát, ngày hiệu lực |
| **Dashboard** | Bộ lọc, refresh, phân quyền có che số liệu? | Nhật ký refresh, vai trò thử nghiệm, ảnh hưởng filter |

Một biểu đồ trống có thể do **phân quyền**: quản lý cửa hàng A không được xem cửa hàng B. Trường hợp này là hành vi bảo mật hợp lệ nếu thiết kế đúng, không phải dữ liệu thất lạc. Khi kiểm thử cần phân biệt **không có quyền** với **không có dữ liệu** nhưng không tiết lộ số liệu hoặc sự tồn tại của đối tượng ngoài quyền cho người không được phép.

## 6. Tình huống xuyên suốt: năm cửa hàng trong báo cáo ngày

Giả sử chuỗi bán lẻ **An Bình** có 5 cửa hàng. Dashboard phải công bố doanh thu ngày **14/12/2026** trước 08:00 ngày **15/12/2026** theo giờ Việt Nam. Doanh thu trong ví dụ là **giá trị giao dịch bán hoàn tất, VND chưa VAT**, không phát sinh hoàn tiền trong kỳ; ví dụ chỉ dùng để học cách kiểm tra dữ liệu thiếu.

Trước thời điểm phát hành, nhóm BI kiểm tra lịch hoạt động, báo cáo kết sổ của POS và kết quả nạp/biến đổi:

| Cửa hàng | Hoạt động ngày 14/12? | Control của nguồn | Raw nhận được | Đã chấp nhận | Kết luận |
|---|---|---|---|---|---|
| **ST-01** | Có | 20 đơn, **8.000.000 VND**, đã chốt | 20 đơn / 8.000.000 | 20 đơn / 8.000.000 | `COMPLETE` |
| **ST-02** | Có | Xác nhận **0 đơn, 0 VND**, đã chốt | 0 dòng, có tín hiệu kết sổ | 0 dòng / 0 | `CONFIRMED_ZERO` |
| **ST-03** | Có | Chưa nhận file và xác nhận kết sổ | Không có | Không có | `SOURCE_MISSING` |
| **ST-04** | Có | 12 đơn, **4.500.000 VND**, đã chốt | 12 đơn / 4.500.000 | 10 đơn / **3.900.000** | `PROCESSING_ERROR`; còn 2 đơn, 600.000 VND ở quarantine |
| **ST-05** | **Không**, đóng theo lịch | Không yêu cầu kết sổ bán hàng | Không có | Không có | `NOT_APPLICABLE` |

Đây là bộ dữ liệu **giả định**, có đủ chi tiết để tự tính và kiểm tra, không phải một mức chuẩn chung cho mọi doanh nghiệp.

### 6.1. Điều được phép kết luận

- **ST-01:** dữ liệu đã qua kiểm tra, có thể báo **8.000.000 VND**.
- **ST-02:** số **0 VND** có bằng chứng vì nguồn đã xác nhận kết sổ không đơn và không thiếu kênh thuộc KPI.
- **ST-03:** **chưa biết** doanh thu; thay bằng 0 sẽ ghi sai thực tế có thể đã bán.
- **ST-04:** đã nhận đủ raw nhưng chỉ 10/12 đơn hợp lệ; **3.900.000 VND là phần được chấp nhận**, chưa phải doanh thu cuối cùng của cửa hàng. Phần thiếu đã biết là **600.000 VND**, nhưng chỉ được tính vào chỉ số chính thức sau khi lỗi được xử lý và đối soát.
- **ST-05:** đóng theo lịch, **không thuộc mẫu số cửa hàng mở bán**; nếu cần KPI “doanh thu toàn bộ danh mục cửa hàng” phải ghi rõ cách hiển thị cửa hàng không hoạt động.

### 6.2. Tính các con số kiểm soát

Ở phạm vi các cửa hàng **đã gửi raw** (ST-01 và ST-04):

- Số bản ghi nguồn = `20 + 12 = 32`.
- Số bản ghi được chấp nhận = `20 + 10 = 30`.
- Số bản ghi lỗi = `2`.
- Tỷ lệ chấp nhận nguồn đã nhận = `30 / 32 = 93,75%`.
- Giá trị được chấp nhận từ ST-01 và ST-04 = `8.000.000 + 3.900.000 = 11.900.000 VND`.
- Tổng giá trị kiểm soát nguồn đã gửi của hai cửa hàng = `8.000.000 + 4.500.000 = 12.500.000 VND`.
- Chênh lệch giá trị đã xác định do quarantine = `12.500.000 − 11.900.000 = 600.000 VND`.

Ở phạm vi **bốn cửa hàng dự kiến mở bán**, chỉ ST-01 và ST-02 có thông tin **đủ và đáng tin cậy cho báo cáo chính thức**. Tỷ lệ bao phủ đầy đủ là `2 / 4 = 50%`. ST-03 thiếu hoàn toàn, ST-04 chưa đủ sau xử lý. Vì thế không được công bố **11.900.000 VND** là **tổng doanh thu đầy đủ của chuỗi** và cũng chưa được tự nâng thành **12.500.000 VND** cho toàn chuỗi: số liệu ST-03 vẫn chưa biết.

Một bảng trình bày an toàn:

| Cửa hàng | Doanh thu có thể công bố như số đã xác nhận | Trạng thái |
|---|---:|---|
| ST-01 | 8.000.000 | Đầy đủ, đã đối soát |
| ST-02 | 0 | Không có đơn, đã kết sổ |
| ST-03 | — | Chưa nhận dữ liệu |
| ST-04 | — | Chưa đạt đối soát; 3.900.000 VND tạm đã xử lý |
| ST-05 | N/A | Đóng theo lịch, không thuộc phạm vi |

Trong bản theo dõi chất lượng nội bộ có thể hiển thị **tổng tạm 11.900.000 VND cho các dòng đã chấp nhận**, nhưng phải gắn nhãn *chưa đủ phạm vi* và **không dùng làm KPI đã chốt**. Tùy quy định dự án, có thể giữ phiên báo cáo cuối cùng đã xác nhận của kỳ trước; nếu làm vậy cần hiển thị rõ ngày/phiên dữ liệu đang cũ.

## 7. Xác nhận “không giao dịch” bằng cách nào?

Một hệ thống nguồn xuất tệp **chỉ khi có giao dịch** tạo ra khoảng trống khó giải thích. Khi đó nên bổ sung cơ chế **control/heartbeat** độc lập với chi tiết bán hàng:

| Cơ chế | Bằng chứng | Giới hạn cần lưu ý |
|---|---|---|
| Báo cáo kết sổ cuối ngày | `store_id`, ngày, `closed_at`, số đơn, tổng tiền | Cần xác nhận đủ quầy, ca và kênh theo KPI |
| Manifest/tệp control | Danh sách file kỳ vọng, checksum, số dòng, số tiền | File tồn tại chưa chứng minh nội dung đúng nếu không đối soát |
| Heartbeat hoặc tín hiệu nguồn hoạt động | Nguồn đã chạy, tiến trình không lỗi | Heartbeat **không tự chứng minh 0 giao dịch** |
| API summary/đối soát tổng | Tổng đơn theo ngày và trạng thái, phạm vi nguồn | Cần thống nhất trạng thái, timezone, độ trễ |
| Bảng lịch hoạt động | Cửa hàng mở/đóng, kênh có hiệu lực | Chỉ xác định **đáng lẽ phải thu dữ liệu**, không thay bằng chứng nguồn |

Để công nhận `CONFIRMED_ZERO`, cần có **bằng chứng đầy đủ của đúng kỳ, đúng cửa hàng/kênh, đúng trạng thái giao dịch và đúng thời điểm chốt**. Một file rỗng do lỗi ghi hoặc API trả mảng rỗng vì token hết quyền không thể dùng làm chứng cứ không có giao dịch.

Nếu doanh nghiệp chưa có cơ chế kết sổ, hãy coi kết quả **“không có dòng” là chưa xác minh** và thiết kế bổ sung control ở nguồn hoặc quy trình người phụ trách xác nhận. Không tạo giá trị 0 như một cách đơn giản hóa cho người xem dashboard.

## 8. Thiết kế mô hình giữ được sự khác biệt giữa NULL, 0 và N/A

Để BI thể hiện đầy đủ ý nghĩa, nên tách **giá trị đo** khỏi **trạng thái khả dụng** của dữ liệu.

Ví dụ bảng bao phủ theo ngày và cửa hàng:

| Trường | Kiểu minh họa | Ý nghĩa |
|---|---|---|
| `business_date` | DATE | Ngày nghiệp vụ theo timezone đã chốt |
| `store_id` | TEXT | Mã cửa hàng chuẩn |
| `expected_to_operate` | BOOLEAN | Cửa hàng nằm trong lịch hoạt động ngày đó |
| `source_closed_at_utc` | TIMESTAMP nullable | Nguồn đã xác nhận kết sổ hay chưa |
| `source_order_count` | INTEGER nullable | Số đơn ở báo cáo control; `0` có nghĩa thật khi nguồn xác nhận |
| `source_amount_vnd` | DECIMAL nullable | Số tiền từ nguồn đã chốt theo cùng KPI |
| `accepted_order_count` | INTEGER nullable | Số đơn đã qua kiểm tra |
| `accepted_amount_vnd` | DECIMAL nullable | Tổng giá trị đã qua kiểm tra |
| `quarantine_order_count` | INTEGER | Số đơn bị giữ để điều tra |
| `coverage_status` | TEXT | `COMPLETE`, `CONFIRMED_ZERO`, `SOURCE_MISSING`... |
| `data_quality_reason` | TEXT nullable | Mã lỗi và liên kết tới bản ghi ngoại lệ |
| `batch_id`, `checked_at_utc` | TEXT/TIMESTAMP | Truy vết đợt nạp và thời điểm đánh giá |

Quy tắc biểu diễn:

- **Có số liệu đáng tin cậy:** `coverage_status = COMPLETE` hoặc `CONFIRMED_ZERO` và trường số tiền là giá trị đã chấp nhận (có thể là 0).
- **Chưa xác minh:** giá trị KPI chính thức là **NULL/blank** và đi kèm trạng thái lý do, dù hệ thống có một số tiền tạm trong staging.
- **Không áp dụng:** trường số liệu báo cáo có thể là blank, còn `coverage_status = NOT_APPLICABLE`; việc tính mẫu số phụ thuộc định nghĩa KPI.
- **Đã công bố nhưng dữ liệu nguồn sửa:** cập nhật số sau khi đối soát, lưu phiên bản và thời điểm hiệu lực để giải thích vì sao kỳ cũ thay đổi.

Đừng mã hóa “không có dữ liệu” bằng một số giả như **−1**, **999999** trong cột tiền: các phép cộng và biểu đồ có thể tính nhầm. Cũng không dùng một nhãn “N/A” trong cột số khiến cả cột bị đọc thành Text. Nên giữ **cột số kiểu số** và **cột trạng thái kiểu phân loại**.

### Quy tắc SQL minh họa để không lấp 0 sai

Giả sử đã có:

- `store_operating_calendar`: mỗi ngày × cửa hàng với `is_open`.
- `source_close_control`: một dòng kết sổ đã kiểm chứng cho ngày × cửa hàng với `batch_id`, `verified_complete` và `source_order_count`.
- `curated_sales_daily`: tổng dòng đã chấp nhận với `accepted_order_count`, `accepted_amount_vnd`; có thể **không có dòng** nếu không phát sinh đơn.
- `dq_exception_daily`: số bản ghi bị quarantine theo ngày × cửa hàng; vắng dòng nghĩa là 0 ngoại lệ **chỉ sau khi batch đã hoàn thành kiểm tra**.

```sql
SELECT
    c.business_date,
    c.store_id,
    CASE
        WHEN c.is_open = FALSE THEN 'NOT_APPLICABLE'
        WHEN s.batch_id IS NULL
          OR COALESCE(s.verified_complete, FALSE) = FALSE
          OR s.source_order_count IS NULL THEN 'SOURCE_MISSING'
        WHEN COALESCE(q.quarantine_order_count, 0) > 0
          OR COALESCE(a.accepted_order_count, 0)
             + COALESCE(q.quarantine_order_count, 0)
             <> s.source_order_count THEN 'PROCESSING_ERROR'
        WHEN s.source_order_count = 0 THEN 'CONFIRMED_ZERO'
        ELSE 'COMPLETE'
    END AS coverage_status,
    CASE
        WHEN c.is_open = TRUE
         AND s.batch_id IS NOT NULL
         AND COALESCE(s.verified_complete, FALSE) = TRUE
         AND s.source_order_count IS NOT NULL
         AND COALESCE(q.quarantine_order_count, 0) = 0
         AND COALESCE(a.accepted_order_count, 0)
             = s.source_order_count
        THEN COALESCE(a.accepted_amount_vnd, 0)
        ELSE NULL
    END AS reportable_amount_vnd
FROM store_operating_calendar AS c
LEFT JOIN source_close_control AS s
    ON c.business_date = s.business_date
   AND c.store_id = s.store_id
LEFT JOIN curated_sales_daily AS a
    ON c.business_date = a.business_date
   AND c.store_id = a.store_id
LEFT JOIN dq_exception_daily AS q
    ON c.business_date = q.business_date
   AND c.store_id = q.store_id;
```

**Phạm vi của ví dụ SQL:** nguồn control ghi **số đơn**, curated cũng đếm **đơn**, và không có trường hợp đơn một nguồn sinh nhiều dòng ở một tầng khác. Nếu dữ liệu thực tế có **grain dòng hàng**, phải đổi thành cùng grain hoặc so khớp danh sách đơn duy nhất; phép kiểm `COUNT` sai grain có thể báo thiếu giả. Trước khi đưa vào sản xuất, cần thêm đối soát **tổng tiền, trạng thái đơn, ngày chốt, độ mới của batch và đầy đủ mọi kênh**, bởi khớp số lượng bản ghi chưa chứng minh khớp tiền.

Lưu ý `COALESCE(..., 0)` trong câu SQL chỉ dùng để đếm **dòng chấp nhận/ngoại lệ trong batch đã xác nhận đầy đủ**. Đó không phải quy tắc thay mọi giá trị thiếu trong dữ liệu thực bằng 0.

## 9. Cách xử lý tùy nguyên nhân và mục đích phân tích

Không có một phương pháp “điền thiếu” phù hợp mọi cột và mọi KPI. Một chính sách nên quyết định theo **ý nghĩa trường, nguyên nhân, mức trọng yếu và mục đích sử dụng**:

| Tình huống | Hướng xử lý ưu tiên | Điều không nên làm |
|---|---|---|
| Thiếu file/partition/API | Nạp lại, kiểm tra phân trang/quyền, đối soát control | Gán doanh thu 0 hoặc dùng giá trị hôm trước như thực tế |
| Bản ghi raw bị lỗi parse | Giữ raw, lưu lỗi, sửa locale/kiểu, tái xử lý | `try ... otherwise 0` để che lỗi |
| Mã cửa hàng không tìm được dimension | Kiểm tra mapping/ngày hiệu lực; xử lý khóa lạ | Gán sang cửa hàng “gần giống” theo tên |
| Giá trị **không áp dụng** | Lưu trạng thái N/A; loại khỏi mẫu số nếu KPI yêu cầu | Tính N/A là 0 trong mọi trường hợp |
| Đã xác nhận không có giao dịch | Hiển thị 0, lưu bằng chứng kết sổ | Đánh thành missing vì fact không có dòng |
| Khách không cung cấp thuộc tính | Giữ NULL và trạng thái nếu cần; chỉ phân tích tập có giá trị khi nêu rõ | Tự suy diễn thuộc tính cá nhân |
| Dữ liệu đến muộn | Cập nhật/reprocess đúng kỳ nghiệp vụ, ghi chú số liệu chưa chốt | Ghi vào ngày nạp chỉ để tránh sửa kỳ cũ |
| Thiếu biến trong mô hình thống kê | Khảo sát cơ chế thiếu, thử phương án và độ nhạy | Điền trung bình rồi coi là dữ liệu quan sát thật |

### Khi nào được điền dữ liệu (*imputation*)?

**Imputation** là ước lượng giá trị không quan sát được theo quy tắc hoặc mô hình. Phương pháp này đôi khi phù hợp với **phân tích thăm dò, dự báo, mô hình thống kê**, khi có giả định rõ, mục tiêu và phương pháp kiểm định. Ví dụ, ước lượng nhiệt độ cảm biến mất tín hiệu vài phút để vẽ xu hướng có thể được xem xét, nhưng cần **gắn cờ giá trị ước lượng**.

Với **doanh thu, hoàn tiền, tồn kho và KPI tài chính đã chốt**, không tự điền trung bình, kéo giá trị trước (*forward fill*) hoặc nội suy để tạo số “thực tế”. Tồn kho cuối ngày hôm qua không chứng minh tồn kho hôm nay; doanh thu một cửa hàng hôm qua không chứng minh hôm nay bằng số đó.

Khi cần một **ước lượng phục vụ dự báo hoặc quyết định tạm thời**, nên tách thành các measure khác nhau:

- `observed_sales_amount_vnd`: doanh thu quan sát đã đối soát.
- `estimated_sales_amount_vnd`: doanh thu ước lượng với phương pháp/giả định minh bạch.
- `data_status` hoặc `is_imputed`: chỉ báo chất lượng và khả năng so sánh.

Dashboard phải phân biệt trực quan và trong chú thích giữa **số quan sát, số ước lượng, số đang chờ và dữ liệu không áp dụng**.

## 10. MCAR, MAR, MNAR: góc nhìn thống kê về dữ liệu thiếu

Ngoài nguyên nhân kỹ thuật, phân tích thống kê thường phân biệt cơ chế thiếu để đánh giá **nguy cơ thiên lệch**:

| Cơ chế | Giải thích | Ví dụ minh họa | Rủi ro |
|---|---|---|---|
| **MCAR** (*Missing Completely At Random*) | Xác suất thiếu không phụ thuộc các giá trị quan sát hoặc chưa quan sát trong mô hình đang xét | Một số phiếu khảo sát bị hỏng ngẫu nhiên trong quá trình lưu trữ, không liên quan người trả lời hay câu trả lời | Bỏ dòng có thể giảm cỡ mẫu; điều kiện MCAR cần được xem xét, không tự kết luận |
| **MAR** (*Missing At Random*) | Sau khi điều kiện hóa trên các biến đã quan sát, xác suất thiếu không còn phụ thuộc giá trị đang thiếu | Tỷ lệ thiếu câu hỏi thu nhập khác theo nhóm tuổi đã được ghi nhận, nhưng giả định không phụ thuộc thu nhập thật khi đã xét tuổi | Phân tích/điền cần xét biến quan sát liên quan |
| **MNAR** (*Missing Not At Random*) | Xác suất thiếu vẫn phụ thuộc giá trị chưa quan sát, kể cả khi đã xét biến quan sát | Người thu nhập rất cao có xu hướng không khai thu nhập chính xác vì chính mức thu nhập đó | Bỏ dòng hoặc điền trung bình dễ làm lệch kết quả |

Đây là những **giả định về quá trình phát sinh dữ liệu thiếu**, không thể xác nhận chỉ bằng nhìn thấy các ô NULL. Có thể kiểm tra mối liên hệ giữa cờ thiếu và các biến quan sát, nhưng không thể từ đó chứng minh hoàn toàn MAR hay loại trừ MNAR. Khi phân tích có ảnh hưởng lớn, cần làm **phân tích độ nhạy**, xem xét cách thu thập và thảo luận với chuyên gia phương pháp.

Trong công việc BI vận hành, **khảo sát đường đi của dữ liệu và kiểm tra tính đầy đủ nguồn là bước ưu tiên**. Không dùng MCAR/MAR/MNAR để biện minh cho việc bỏ qua file thiếu hoặc job ETL lỗi: đó là những vấn đề kỹ thuật có thể xác định và khắc phục.

## 11. Đo chất lượng dữ liệu thiếu mà không đánh tráo mẫu số

Tùy câu hỏi, cần các chỉ số **khác nhau**:

| Chỉ số | Mẫu số thích hợp | Tác dụng |
|---|---|---|
| **Tỷ lệ bao phủ nguồn** | Số đơn vị nguồn/kỳ **đáng lẽ phải có** | Phát hiện mất trọn cửa hàng, kênh hoặc ngày |
| **Tỷ lệ bản ghi chấp nhận** | Số bản ghi nguồn **thực đã nhận và kiểm đếm** | Đánh giá lỗi parse/mapping/quarantine của phần đã đến |
| **Độ đầy đủ trường** | Số bản ghi mà trường **bắt buộc áp dụng** | Tránh tính N/A như thiếu bất thường |
| **Tỷ lệ đúng hạn** | Số kỳ/batch dự kiến theo lịch | Đánh giá khả năng cung cấp trước thời điểm quyết định |
| **Giá trị bị ảnh hưởng** | Tổng tiền có thể đối soát theo phạm vi đã nhận | Phát hiện số ít dòng lỗi nhưng giá trị lớn |
| **Thời gian xử lý ngoại lệ** | Các sự cố/ngoại lệ có ghi nhận | Theo dõi hiệu quả sửa lỗi và nạp lại |

Các công thức minh họa:

```text
Coverage rate =
    số ngày × đơn vị nguồn đủ, đã kiểm chứng
    / số ngày × đơn vị nguồn cần có

Acceptance rate =
    số bản ghi hợp lệ được chấp nhận
    / số bản ghi nguồn đã nhận trong phạm vi kiểm đếm

Required-field completeness =
    số giá trị hợp lệ đã có
    / số bản ghi mà trường bắt buộc áp dụng
```

Nếu mẫu số bằng 0 (ví dụ không có cửa hàng nào được kỳ vọng mở bán trong kỳ), kết quả tỷ lệ là **không áp dụng/chưa xác định**, không tự hiển thị 100%. Phải mô tả riêng các trường hợp bản ghi trùng, bản sửa và lô được gửi lại: trước khi tính acceptance rate cần thống nhất **đếm bản ghi nguồn vật lý hay bản ghi nghiệp vụ duy nhất**.

**Đừng chỉ nhìn tỷ lệ dòng:** 99% số dòng hợp lệ vẫn có thể đi kèm lỗi lớn nếu 1% còn lại là các giao dịch giá trị cao. Nên đo cả **số dòng lỗi, tiền lỗi, đơn vị/kỳ bị ảnh hưởng**. Không kết luận một bộ dữ liệu hoàn chỉnh chỉ từ tỷ lệ trống của một trường, vì có thể mất nguyên nhóm bản ghi.

## 12. Excel, Power Query, Power BI, Tableau và Looker biểu diễn thiếu dữ liệu ra sao?

### 12.1. Excel và bảng tính nhập liệu

Excel có ô thật sự trống, ô chứa công thức trả về `""`, ô chứa `0`, ô chứa khoảng trắng và lỗi công thức. Chúng không phải luôn được hàm thống kê xử lý giống nhau.

- `COUNTBLANK` đếm ô trống và có thể đếm ô mà công thức trả về chuỗi rỗng; kết quả cần diễn giải theo loại dữ liệu.
- `COUNTA` đếm ô có nội dung, kể cả công thức trả về `""`; không đồng nghĩa số giá trị nghiệp vụ hợp lệ.
- `COUNTIF(range,0)` đếm giá trị bằng 0 theo quy tắc của Excel; không xác nhận đó là 0 thực tế.
- `TRIM` và kiểm tra độ dài có thể giúp phát hiện chuỗi chứa khoảng trắng; cần để ý khoảng trắng đặc biệt trong dữ liệu sao chép.

Thay vì dùng một hàm đếm để quyết định mọi trường hợp, hãy tạo **bảng ngày × cửa hàng kỳ vọng**, cột trạng thái nguồn, cột giá trị số và cột lý do. Dùng Data Validation cho các trạng thái nhập tay, khóa công thức quan trọng và giữ bản dữ liệu gốc để đối soát.

### 12.2. Power Query

Power Query có thể **đánh dấu lỗi chuyển kiểu trước khi thay giá trị**, ví dụ thêm cột kết quả `try`:

```powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="RawOrders"]}[Content],
    Parsed = Table.AddColumn(
        Source,
        "amount_parse",
        each try Number.FromText([amount_text], "vi-VN")
    ),
    WithError = Table.AddColumn(
        Parsed,
        "amount_parse_error",
        each [amount_parse][HasError],
        type logical
    ),
    WithAmount = Table.AddColumn(
        WithError,
        "amount_vnd",
        each if [amount_parse_error]
             then null
             else [amount_parse][Value],
        type nullable number
    )
in
    WithAmount
```

Ví dụ này giả định cột `amount_text` đã được đọc đúng dạng Text và nguồn sử dụng locale Việt Nam; không dùng khi tiền gốc có chuẩn khác. Cần kiểm tra **giá trị nguồn là null/chuỗi trống** riêng với **lỗi parse**: `try` thành công với giá trị null không tự có nghĩa là giá trị đã hợp lệ. Lưu bảng lỗi, số dòng và tiền bị ảnh hưởng thay vì âm thầm `Remove Errors` rồi quên phần bị loại.

### 12.3. Power BI

Trong Power BI, measure không có dữ liệu phù hợp thường trả về `BLANK()`. Hàm `COALESCE([Sales], 0)` có thể tiện cho hiển thị, nhưng **chỉ nên biến BLANK thành 0 khi cờ completeness cho biết nguồn đầy đủ và ngày/cửa hàng hợp lệ**. Một bảng fact không có dòng chưa đủ để suy ra 0.

Mô hình nên có **dimension ngày, cửa hàng và bảng kiểm soát bao phủ**; dùng measure hoặc lớp chuẩn áp dụng logic:

- Nếu `coverage_status = CONFIRMED_ZERO`, hiển thị 0.
- Nếu `coverage_status = COMPLETE`, hiển thị số đối soát.
- Nếu `SOURCE_MISSING`, `PROCESSING_ERROR` hoặc `PENDING_LATE`, trả BLANK và hiển thị cảnh báo.
- Nếu `NOT_APPLICABLE`, hiển thị N/A hoặc bỏ khỏi mẫu số theo KPI.

Chú ý: một measure tổng theo nhiều cửa hàng phải **kiểm tra bao phủ ở cấp tổng**. Không được cộng các cửa hàng đầy đủ rồi gắn nhãn “tổng chuỗi” nếu còn cửa hàng thiếu.

### 12.4. Tableau và Looker

Tương tự, cả hai công cụ có thể hiển thị NULL/blank khi phép nối hoặc measure không có giá trị. Các hàm thay NULL bằng 0 như `ZN` trong Tableau hoặc `COALESCE` ở tầng SQL/LookML chỉ nên dùng khi quy tắc nghiệp vụ đã chứng minh đó là **0 thực tế**. Nên:

1. Dùng cùng bảng kỳ vọng và trạng thái chất lượng ở **tầng dữ liệu chuẩn**.
2. Đặt nhãn người dùng dễ hiểu: “Chưa nhận dữ liệu”, “Chờ đối soát”, “Không áp dụng”, “Không có giao dịch”.
3. Cảnh báo nếu bộ lọc làm mất nhóm cửa hàng/kênh bắt buộc.
4. Hiển thị **thời điểm cập nhật, thời điểm nguồn chốt và phạm vi chưa đầy đủ**.

Không sửa số liệu chỉ ở giao diện Tableau/Looker để che lỗi nguồn; nhiều báo cáo phải dùng cùng hợp đồng dữ liệu.

## 13. Quy trình xử lý ngoại lệ và trách nhiệm

Một lỗi thiếu dữ liệu phải có **chủ sở hữu**, cách phân loại, hạn xử lý và dấu vết thay đổi. Quy trình tối thiểu:

1. **Phát hiện:** job kiểm tra nhận diện kỳ/cửa hàng thiếu, NULL bắt buộc, sai số đối soát hoặc báo cáo chốt trễ.
2. **Khoanh vùng:** xác định nguồn, `batch_id`, ngày nghiệp vụ, khóa, số dòng/giá trị bị ảnh hưởng.
3. **Phân loại:** `NOT_APPLICABLE`, `CONFIRMED_ZERO`, `UNKNOWN`, `SOURCE_MISSING`, `PROCESSING_ERROR` hoặc `PENDING_LATE`; kèm bằng chứng.
4. **Đánh giá mức trọng yếu:** KPI nào, ai dùng, có nguy cơ ra quyết định sai hoặc vi phạm quyền dữ liệu không?
5. **Quyết định công bố:** chặn, đánh dấu chưa chốt, tạm dùng phiên đã xác nhận hoặc công bố kèm giới hạn theo thẩm quyền được duyệt.
6. **Khắc phục:** nguồn gửi lại, sửa mapping/parse, xử lý quarantine và chạy lại bằng cơ chế không nhân bản ghi.
7. **Đối soát lại:** kiểm tra count, tiền, khóa, nhóm/kỳ và dữ liệu đã đến đích dashboard.
8. **Đóng sự cố:** ghi nguyên nhân gốc, biện pháp phòng ngừa, kỳ/phiên bị sửa và người xác nhận.

### Ai chịu trách nhiệm phần nào?

| Vai trò | Trách nhiệm chính |
|---|---|
| **Chủ dữ liệu nguồn** | Xác nhận nguồn thực sự có/không có giao dịch, thời điểm chốt và tổng kiểm soát |
| **Data engineer / người quản lý pipeline** | Kiểm tra file/API, batch, schema, mapping, quarantine, chạy lại |
| **BI developer / người xây semantic** | Kiểm tra grain, bộ lọc, quyền, logic measure và thông báo trên dashboard |
| **Chủ KPI nghiệp vụ** | Duyệt ý nghĩa 0/N/A/thiếu, mức chấp nhận, cách tính và quy tắc phát hành |
| **Người vận hành báo cáo** | Theo dõi lịch, cảnh báo, phát hành/chặn phiên và thông báo người dùng |

Ví dụ, nếu ST-03 chưa gửi file lúc 07:00, không nên để BI developer tự quyết định “không có doanh thu” khi chủ nguồn chưa xác minh. Nếu dashboard nhầm quyền khiến trưởng vùng không thấy cửa hàng hợp lệ, nhóm BI/IT phải kiểm tra quyền theo vai trò mà vẫn bảo vệ dữ liệu người dùng không được phép xem.

### Sổ ngoại lệ đề xuất

| Thuộc tính | Ví dụ |
|---|---|
| `issue_id` | `DQ-20261215-03` |
| Phạm vi | ST-03, ngày 2026-12-14, kênh POS |
| Dạng thiếu | `SOURCE_MISSING` |
| Bằng chứng | Không có control cuối ngày và chưa thấy batch POS |
| Tác động | Tổng chuỗi chưa đủ; chưa xác định giá trị thiếu |
| Người xử lý | Chủ POS và data engineer |
| Hành động | Kiểm tra kết sổ, nhận lại file, đối soát, rerun |
| Trạng thái | Đang xử lý; chưa chốt KPI |
| Hoàn tất | Ngày xác minh, batch mới, chênh lệch, người duyệt |

Nên giám sát **tỷ lệ bao phủ, độ trễ, dòng quarantine, giá trị bị ảnh hưởng và thời gian giải quyết** theo nguồn, cửa hàng và kỳ. Nguồn bị trễ lặp đi lặp lại cần giải quyết lịch chốt hoặc hợp đồng dữ liệu, không chỉ chạy lại thủ công mỗi ngày.

## 14. Các sai lầm thường gặp khi xử lý dữ liệu thiếu

| Sai lầm | Hậu quả | Cách thay thế |
|---|---|---|
| Thay mọi `NULL` bằng 0 | Biến nguồn chưa đến thành doanh thu 0, làm sai trung bình và tổng | Chỉ điền 0 khi có xác nhận nghiệp vụ và nguồn |
| Chỉ đếm ô trống trong bảng nhận được | Không phát hiện mất nguyên cửa hàng hoặc ngày | Tạo tập kỳ vọng, kiểm tra bao phủ |
| Dùng `INNER JOIN` rồi bỏ các dòng không khớp | Mất giao dịch hợp lệ, che lỗi khóa/mapping | Giữ raw, kiểm tra left/anti join, đưa ngoại lệ |
| `Remove Errors` mà không ghi log | Báo cáo “sạch” nhưng thiếu tiền và số đơn | Lưu quarantine, đo số dòng và tiền loại |
| Điền trung bình cho doanh thu thực tế | Che trễ nguồn, làm số liệu giả thành số kế toán | Tách KPI quan sát và ước lượng, ghi giả định |
| Nhìn thấy file rỗng thì kết luận 0 đơn | File có thể hỏng hoặc chưa đủ nguồn | Kiểm tra control kết sổ, checksum, số dòng |
| Coi cửa hàng đóng là bán 0 | Làm sai KPI cửa hàng hoạt động | Phân loại `NOT_APPLICABLE` và mẫu số đúng |
| Dùng số tiền tạm của cửa hàng thiếu như số cuối | Công bố sai tổng chuỗi | Khóa công bố hoặc gắn trạng thái chưa đầy đủ |
| Bù missing bằng số kỳ trước nhưng không thông báo | Người dùng không biết dữ liệu đã cũ | Hiển thị phiên, ngày dữ liệu và thông báo stale |
| Bỏ qua quyền truy cập khi thấy ô trống | Điều tra nhầm hoặc lộ thông tin người khác | Phân biệt giới hạn quyền với tình trạng nguồn |

## 15. Bài thực hành: phân loại thiếu và quyết định phát hành

**Bối cảnh:** Công ty phân phối giả định có **6 điểm bán**. Báo cáo số đơn và doanh thu ngày **12/12/2026** phải sẵn sàng trước 08:00 ngày **13/12/2026**, theo giờ Việt Nam. KPI là **giá trị đơn bán hoàn tất**, VND chưa VAT; không có giảm giá, hoàn tiền trong bài tập. Theo lịch, **5 điểm bán hoạt động**, một điểm bảo trì theo kế hoạch. Bảng kiểm soát ghi nhận:

| Điểm bán | Lịch | Báo cáo kết sổ nguồn | Raw đã nhận | Bản ghi hợp lệ | Ghi chú |
|---|---|---|---|---|---|
| A | Mở | 15 đơn, 4.200.000 VND, đã chốt | 15 | 15 đơn / 4.200.000 VND | Không lỗi |
| B | Mở | 0 đơn, 0 VND, đã chốt | 0, có control | 0 | Không phát sinh |
| C | Mở | Chưa có control | Không có | Không có | API trả lỗi khi lấy trang đầu |
| D | Mở | 10 đơn, 2.500.000 VND, đã chốt | 10 | 8 đơn / 2.000.000 VND | 2 đơn / 500.000 VND không parse được mã sản phẩm |
| E | Mở | 5 đơn, 1.100.000 VND, đã chốt | 5 | 5 đơn / 1.100.000 VND | Đã kiểm tra khớp |
| F | Đóng theo lịch | Không yêu cầu chốt | Không có | Không có | Bảo trì toàn ngày |

Mọi dòng ở bảng trên là **dữ kiện của bài tập**, không cộng chung với ví dụ An Bình ở phần trước.

**Nhiệm vụ:**

1. Gán trạng thái cho A–F: **đầy đủ, không giao dịch có xác nhận, thiếu nguồn, lỗi xử lý, không áp dụng**.
2. Xác định **mẫu số điểm bán kỳ vọng**, số điểm bán đủ điều kiện có số liệu chính thức và tỷ lệ bao phủ đầy đủ.
3. Tính **số dòng raw đã nhận**, số dòng hợp lệ, số dòng quarantine và tỷ lệ chấp nhận phần đã nhận. Giải thích vì sao chỉ số này không phản ánh đủ phạm vi báo cáo.
4. Tính tổng tiền **được chấp nhận từ các dòng đã xử lý**, tổng tiền ở các control **đã nhận**, chênh lệch đã xác định và nêu có được công bố tổng đó như doanh thu đầy đủ toàn công ty không.
5. Với C và D, đề xuất **bằng chứng điều tra, chủ sở hữu, cách khôi phục** và điều kiện trước khi phát hành.
6. Viết một thông báo hai câu cho người dùng dashboard giải thích vì sao chỉ số tổng chưa được chốt, nhưng B có thể hiển thị 0 còn F hiển thị N/A.

### Gợi ý tự đối chiếu

- **A và E**: `COMPLETE`; **B**: `CONFIRMED_ZERO`; **C**: `SOURCE_MISSING`; **D**: `PROCESSING_ERROR`; **F**: `NOT_APPLICABLE`.
- Mẫu số đang mở là **5 điểm bán** A–E. Có **3/5 điểm bán đủ điều kiện chốt số** là A, B, E; tỷ lệ bao phủ đầy đủ **60%**. Không đưa F vào mẫu số cửa hàng mở.
- Dòng raw đã nhận: `15 + 0 + 10 + 5 = 30`. Hợp lệ: `15 + 0 + 8 + 5 = 28`; lỗi: `2`; tỷ lệ chấp nhận phần nguồn đã nhận là `28 / 30 = 93,33%` (làm tròn hai chữ số). C thiếu toàn bộ nên không nằm trong mẫu đếm raw, do đó 93,33% không chứng minh tổng đã đầy đủ.
- Tổng tiền được chấp nhận là `4.200.000 + 2.000.000 + 1.100.000 = 7.300.000 VND`. Tổng kiểm soát nguồn đã nhận từ A, B, D, E = `4.200.000 + 0 + 2.500.000 + 1.100.000 = 7.800.000 VND`; chênh đã biết do quarantine là **500.000 VND**. **Không** dùng 7.300.000 hoặc 7.800.000 làm tổng đủ của công ty vì C chưa có dữ liệu.
- C: chủ API/nguồn kiểm tra lỗi, phân trang, quyền và kết sổ, nạp lại; D: data engineer và chủ dữ liệu làm rõ mã sản phẩm, xử lý quarantine, đối soát sau chạy lại. Sau đó phải kiểm tra đủ 5 điểm bán, số đơn/tiền khớp nguồn và kỳ dữ liệu đúng trước khi chốt.

## 16. Checklist trước khi công bố số liệu có nguy cơ thiếu

- [ ] Có danh mục **đơn vị/kỳ được kỳ vọng**, lịch hoạt động và grain rõ ràng.
- [ ] Đã phân biệt **không có sự kiện được xác nhận, không áp dụng, chưa biết, thiếu nguồn, lỗi xử lý và đến muộn**.
- [ ] Không dùng **NULL = 0** khi chưa có bằng chứng kết sổ và đầy đủ nguồn.
- [ ] Các nguồn có control: số bản ghi, tổng tiền, thời điểm chốt, danh mục file/API và kỳ.
- [ ] Có kiểm tra **raw → staging → curated → semantic/dashboard**, lưu batch, số dòng và tiền ở từng bước.
- [ ] Lỗi parse, mapping, join, dedupe và khóa đều có **quarantine/ngoại lệ** với chủ xử lý.
- [ ] KPI đã chốt có **định nghĩa, mẫu số, timezone, quyền xem và quy tắc đến muộn** nhất quán.
- [ ] Các giá trị được điền/ước lượng đều có **phương pháp, cờ nhận diện và giới hạn sử dụng**; không lẫn với số quan sát.
- [ ] Có chỉ số **bao phủ, chấp nhận, đầy đủ trường, đúng hạn, tiền bị ảnh hưởng** với mẫu số phù hợp.
- [ ] Khi batch lỗi, hệ thống **chặn công bố hoặc gắn trạng thái chưa đủ**, hiển thị ngày dữ liệu và người liên hệ.
- [ ] Sau khi khôi phục, chạy lại được mà **không nhân bản ghi**, có đối soát và dấu vết số liệu đã sửa.
- [ ] Chủ KPI/chủ dữ liệu xác nhận chính sách chấp nhận và các ngoại lệ trọng yếu trước khi báo cáo được sử dụng để ra quyết định.

Điểm cốt lõi khi làm sạch dữ liệu cho BI là **khôi phục ý nghĩa của khoảng trống**, không chỉ làm số ô trống giảm đi. Một hệ thống đáng tin phải phân biệt được “không phát sinh”, “không áp dụng”, “chưa biết” và “dữ liệu bị mất trên đường đi”. Khi tình trạng thiếu được ghi nhận, đo lường và giải quyết ở đúng nguồn, báo cáo trên Excel, Power BI, Tableau hay Looker mới hỗ trợ quyết định kinh doanh bằng những số liệu có thể kiểm chứng.
