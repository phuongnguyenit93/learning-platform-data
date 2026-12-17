# Quy định hành vi mặc định và xử lý trạng thái không có dữ liệu

## 1. Vì sao một báo cáo đúng số vẫn có thể khiến người dùng hiểu sai?

Trong **Business Intelligence (BI)**, người dùng không chỉ đọc số liệu mà còn dựa vào **trạng thái giao diện** để đưa ra quyết định. Một trang báo cáo có thể cho kết quả chính xác về mặt phép tính nhưng vẫn gây hiểu lầm khi:

- Mở trang mặc định ở **tháng chưa chốt**, nhưng tiêu đề chỉ ghi “Doanh thu tháng”.
- Bộ lọc mặc định là “Tất cả cửa hàng” trong khi người xem chỉ được phép xem một số cửa hàng, khiến họ tưởng đã thấy toàn công ty.
- Một chỉ số hiển thị **0** dù thực tế **chưa nhận dữ liệu**.
- Truy vấn gặp lỗi nhưng biểu đồ hiện “Không có dữ liệu”, khiến người xem tưởng hoạt động kinh doanh đã ngừng.
- Dashboard cho phép chọn vùng không thuộc phạm vi quyền nhưng hiển thị một trạng thái có thể làm lộ sự tồn tại của dữ liệu bị hạn chế.
- Sau khi người dùng chọn tháng, biểu đồ A được lọc còn bảng B vẫn giữ dữ liệu toàn kỳ mà không giải thích.

Những lỗi này ảnh hưởng trực tiếp tới chất lượng quyết định. Trong chương **Thiết kế báo cáo** của module **BUSINESS_INTELLIGENCE**, báo cáo được xem là một sản phẩm nghiệp vụ có quy tắc về **trạng thái ban đầu, hành vi tương tác, độ mới dữ liệu, thông báo ngoại lệ và hành động khôi phục**. Các nguyên tắc áp dụng cho báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết **đặc tả hành vi mặc định** cho thời gian, phạm vi dữ liệu, bộ lọc, sắp xếp, chỉ số và quyền truy cập.
2. Phân biệt **không có bản ghi**, **giá trị bằng 0 đã xác minh**, **giá trị chưa biết/NULL**, **không áp dụng/N/A**, **chưa nhận dữ liệu**, **dữ liệu chưa đủ kỳ**, **dữ liệu cũ**, **lỗi truy vấn** và **không có quyền**.
3. Chọn nội dung và hành động phù hợp cho các trạng thái ở **cấp trang, bộ lọc, biểu đồ, KPI và bảng chi tiết**.
4. Tránh việc tự động chuyển bộ lọc hoặc tự điền số 0 làm thay đổi ý nghĩa KPI.
5. Tạo quy tắc **empty state, loading, error, stale, partial** có thể kiểm thử và gắn với hạn chót quyết định kinh doanh.
6. Xây dựng ma trận kiểm thử hành vi và tiêu chí nghiệm thu trước khi công bố dashboard.

## 2. “Hành vi mặc định” là một quyết định thiết kế, không phải ngẫu nhiên của công cụ

**Hành vi mặc định** là những gì người dùng sẽ nhìn thấy và điều khiển được **khi mở báo cáo lần đầu hoặc sau khi chọn đặt lại**. Cần quy định rõ vì hai người có thể mở cùng một dashboard ở những trạng thái khác nhau do vai trò, vùng dữ liệu được cấp quyền, lịch sử bộ lọc hoặc thời điểm cập nhật.

| Thành phần | Câu hỏi cần quyết định | Ví dụ quy định |
|---|---|---|
| **Thời gian ban đầu** | Kỳ gần nhất có dữ liệu hay kỳ gần nhất **đã chốt và đạt kiểm tra**? | Mặc định **tháng hoàn chỉnh gần nhất** thay vì tháng hiện tại chưa đủ dữ liệu. |
| **Phạm vi quyền** | “Tất cả” nghĩa là tất cả trong tổ chức hay tất cả **được phép xem**? | Chỉ xem các cửa hàng thuộc phạm vi được cấp quyền. |
| **Bộ lọc nghiệp vụ** | Chọn trạng thái đơn nào và có bao gồm đơn thử nghiệm không? | Chỉ đơn thanh toán hợp lệ theo định nghĩa KPI đã phê duyệt. |
| **Đơn vị** | VND, nghìn VND hay triệu VND? | Dữ liệu tính toán giữ VND; giao diện có thể định dạng triệu VND và ghi rõ. |
| **Trạng thái so sánh** | So với tháng trước, cùng kỳ năm trước hay mục tiêu? | So với tháng trước nếu cả hai kỳ đủ điều kiện và cùng định nghĩa. |
| **Sắp xếp** | Theo doanh thu, tên hay mức chênh lệch? | Mặc định sắp theo chênh lệch với mục tiêu khi báo cáo phục vụ ưu tiên xử lý. |
| **Drill-down và cross-filter** | Bấm vào cột biểu đồ tác động tới những hình nào? | Chọn cửa hàng sẽ lọc bảng chi tiết và KPI liên quan theo quy tắc đã công bố. |
| **Giới hạn hiển thị** | Top 10, tất cả hay phân trang? | Nếu chỉ hiện Top 10, luôn ghi “Top 10” và quy tắc xếp hạng. |
| **Lưu bộ lọc của người dùng** | Mở lại có khôi phục lần chọn trước không? | Phân biệt “mặc định của báo cáo” và “chế độ xem cá nhân đã lưu”. |
| **Làm mới** | Dữ liệu tự làm mới vào lúc nào và thông báo trễ ra sao? | Hiện ngày chốt nghiệp vụ và thời điểm refresh thành công cuối cùng. |
| **Không có dữ liệu** | Khi không có hàng kết quả sẽ hiện gì? | Thông điệp theo nguyên nhân, không tự điền 0 nếu chưa xác minh. |
| **Lỗi** | Truy vấn thất bại có giữ dữ liệu cũ không? | Có thể giữ bản cuối đã kiểm tra với nhãn “dữ liệu cũ”, không coi là hiện tại. |

Mỗi mặc định phải gắn với **quyết định cần hỗ trợ**. Ví dụ, với cuộc họp vận hành đầu ngày, dữ liệu đã chốt của ngày hôm trước thường có giá trị hơn số tạm của ngày hôm nay; với màn hình điều phối đơn đang giao, kỳ cập nhật vài phút có thể cần thiết hơn.

## 3. Phân loại các trạng thái “không có dữ liệu”

Một ô trống không chỉ có một nguyên nhân. Nhóm BI nên dùng một **từ điển trạng thái thống nhất** giữa nguồn dữ liệu, semantic layer và giao diện.

| Trạng thái | Ý nghĩa | Có được hiển thị 0 không? | Ví dụ thông điệp |
|---|---|---|---|
| **ZERO_CONFIRMED** | Nguồn đã kiểm tra đủ phạm vi/kỳ và kết quả nghiệp vụ thật bằng 0. | **Có**, nếu 0 là giá trị có nghĩa của chỉ số. | “0 đơn hàng hợp lệ trong tháng đã chốt.” |
| **EMPTY_FILTER_RESULT** | Truy vấn hợp lệ, nhưng tổ hợp bộ lọc hiện tại không khớp bản ghi nào. | **Không tự động**; phụ thuộc chỉ số và bằng chứng đủ phạm vi. | “Không có bản ghi phù hợp với bộ lọc đã chọn.” |
| **UNKNOWN / NULL** | Không biết giá trị hoặc chưa có dữ kiện cần thiết. | **Không.** | “Chưa có giá trị xác minh cho chỉ số này.” |
| **NOT_APPLICABLE (N/A)** | Chỉ số không có ý nghĩa trên tập đang xét. | **Không.** | “Không thể tính AOV vì số đơn bằng 0.” |
| **NOT_YET_RECEIVED** | Nguồn chưa gửi hoặc chưa hoàn tất kỳ dự kiến. | **Không.** | “Chưa nhận đủ số liệu tháng này từ cửa hàng.” |
| **PARTIAL / INCOMPLETE** | Đã có một phần tập dữ liệu nhưng chưa đạt điều kiện công bố đủ kỳ. | **Không coi tổng tạm là tổng cuối.** | “Đã nhận 2/3 cửa hàng; số liệu tạm thời.” |
| **STALE** | Có phiên bản dữ liệu trước đó nhưng độ mới không đạt yêu cầu. | Giữ số cũ **chỉ nếu hiển thị rõ mốc chốt/trễ**. | “Dữ liệu chưa làm mới theo lịch; bản cuối lúc 07:10 hôm qua.” |
| **LOADING** | Đang tải dữ liệu, chưa có kết quả mới. | **Không thay bằng 0.** | “Đang tải dữ liệu…” |
| **QUERY_ERROR / SOURCE_ERROR** | Kết nối, xác thực, truy vấn hoặc pipeline thất bại. | **Không.** | “Không thể tải số liệu. Thử lại hoặc liên hệ phụ trách.” |
| **ACCESS_DENIED** | Người dùng không có quyền xem tập dữ liệu hoặc chức năng. | **Không.** | “Bạn không có quyền truy cập nội dung này.” |
| **NOT_CONFIGURED** | Chưa kết nối nguồn, chưa thiết lập KPI hoặc cấu hình bắt buộc. | **Không.** | “Báo cáo chưa được cấu hình nguồn dữ liệu.” |

**Không được đồng nhất “tập kết quả SQL có 0 dòng” với “chỉ số nghiệp vụ bằng 0”.** Một truy vấn trả 0 dòng có thể do bộ lọc quá hẹp, nguồn không gửi bản ghi, phân quyền, bảng dữ liệu chưa chốt hoặc sự cố pipeline. Muốn hiển thị 0, phải có **định nghĩa nghiệp vụ và bằng chứng dữ liệu đã bao phủ đủ tập cần quan sát**.

### 3.1. Ba câu hỏi chẩn đoán trạng thái trống

Khi gặp một visual trống:

1. **Có truy vấn được phép và hoàn tất thành công không?** Nếu không, đây là lỗi hoặc vấn đề quyền/cấu hình, không phải zero.
2. **Phạm vi dữ liệu đã được chốt hoặc xác nhận có đủ chưa?** Nếu chưa, đây là trạng thái chưa đến/thiếu kỳ, không phải zero.
3. **Sau khi dữ liệu đã đầy đủ, phép tính này có nghĩa không?** Nếu có, có thể là 0 xác minh; nếu không (ví dụ chia cho 0), phải dùng N/A hoặc BLANK có giải thích.

Từ điển trạng thái không nhất thiết phải tồn tại dưới đúng các tên kỹ thuật trên; nhưng **cùng một nguyên nhân phải được xử lý nhất quán**, có thể truy vết, kiểm thử được.

## 4. Phân biệt 0, NULL, BLANK, không áp dụng và phép chia cho 0

### 4.1. “0” là một khẳng định về nghiệp vụ

Ví dụ, một cửa hàng đã xác nhận trong tháng **không có đơn thanh toán hợp lệ**. Khi phạm vi và kỳ hoàn chỉnh, **số đơn = 0** là giá trị có thể báo cáo.

Nhưng nếu cửa hàng chưa gửi dữ liệu, **chưa biết có bao nhiêu đơn**, không được điền 0 chỉ vì chưa có dòng trong bảng fact. Làm như vậy có thể làm sai số cửa hàng đạt mục tiêu, tỷ lệ tăng trưởng và xếp hạng vùng.

### 4.2. Không áp dụng: mẫu số không có nghĩa

Giả sử **AOV = doanh thu thuần / số đơn**.

- Nếu có 10 đơn và tổng doanh thu bằng 0 theo định nghĩa hợp lệ, **AOV = 0 VND/đơn** là kết quả tính được.
- Nếu **số đơn = 0**, AOV **không xác định**, dù doanh thu cũng bằng 0; hiển thị **N/A** hoặc dấu gạch có tooltip “Không có đơn để tính AOV”, không gán AOV = 0.
- Nếu **chưa nhận dữ liệu số đơn**, AOV là **chưa đủ dữ liệu**, không phải N/A vì 0 đơn.

Một quy tắc minh họa ở tầng semantic:

~~~text
IF data_status != COMPLETE:
    AOV = BLANK
    show data_status explanation
ELSE IF orders = 0:
    AOV = BLANK
    show "Không áp dụng: không có đơn"
ELSE:
    AOV = net_sales / orders
~~~

Một số công cụ chỉ có giá trị **NULL/BLANK** mà không lưu nguyên nhân. Khi đó phải giữ một trường **data_status / quality_status** riêng để giao diện phân biệt các lý do trống. Nếu chỉ nhìn BLANK mà tự chọn một thông điệp chung, người dùng không biết có nên chờ, đổi bộ lọc hay báo lỗi.

### 4.3. Thiếu giá trị ở cấp bản ghi

Không nên thay toàn bộ NULL của bảng giao dịch thành 0 trước khi đánh giá tác động. Ví dụ:

| Dòng | Số đơn hợp lệ | Doanh thu thuần | Ý nghĩa |
|---|---:|---:|---|
| A | 0 | 0 VND | Đã xác nhận không phát sinh đơn. |
| B | NULL | NULL | Chưa nhận số liệu. |
| C | 5 | NULL | Có số đơn, nhưng doanh thu chưa xác minh. |
| D | 5 | 0 VND | Có 5 đơn, tổng doanh thu bằng 0 theo quy tắc đã duyệt. |

Nếu tự chuyển B và C thành số 0, biểu đồ có thể cho tín hiệu cửa hàng hoạt động kém trong khi thực tế là **thiếu dữ liệu**. Chỉ điền 0 khi nguồn hoặc hợp đồng nghiệp vụ xác nhận giá trị 0 có nghĩa.

## 5. Quy định mặc định cho thời gian và kỳ chốt

Thời gian là bộ lọc đặc biệt quan trọng vì **“tháng mới nhất”** không đồng nghĩa **“tháng đầy đủ gần nhất”**.

### 5.1. Bốn mốc thời gian khác nhau

| Khái niệm | Trả lời câu hỏi | Hiển thị khi nào? |
|---|---|---|
| **Event time** | Giao dịch diễn ra lúc nào? | Khi nhóm theo ngày/tháng nghiệp vụ. |
| **Source cutoff / as-of** | Nguồn đã có dữ liệu đáng tin đến mốc nào? | Khi giải thích phạm vi số liệu. |
| **Validation/published time** | Khi nào dữ liệu qua kiểm tra và được công bố? | Khi xác định phiên bản đang phục vụ. |
| **Dashboard refresh time** | Giao diện hoặc extract cập nhật lần cuối khi nào? | Khi người dùng cần biết có đang xem bản cũ không. |

Một dashboard có thể refresh lúc **07:20** nhưng đang phục vụ dữ liệu nguồn chỉ chốt đến **23:59 hôm trước**. Chỉ hiện “Cập nhật lúc 07:20” là chưa đủ nếu người dùng tưởng bao gồm các đơn phát sinh đến 07:20.

### 5.2. Các phương án mặc định

| Mặc định | Khi phù hợp | Rủi ro |
|---|---|---|
| **Kỳ hoàn chỉnh gần nhất** | Báo cáo chính thức, đánh giá KPI, họp quản trị. | Cần cơ chế đánh dấu kỳ đã chốt và xử lý chốt lại. |
| **Ngày hôm qua đã chốt** | Báo cáo vận hành ngày với lịch công bố ổn định. | Nguồn đến trễ làm hôm qua chưa đủ dữ liệu. |
| **Tháng hiện tại đến thời điểm cập nhật** | Điều hành gần thời gian thực, số liệu tạm được chấp nhận. | So sánh sai với cả tháng trước; phải ghi rõ MTD và mốc dữ liệu. |
| **Rolling 7/30 ngày hoàn chỉnh** | Theo dõi xu hướng liên tục với dữ liệu hàng ngày. | Lệch giờ, ngày chưa đủ và định nghĩa “7 ngày” không thống nhất. |
| **Kỳ người dùng lưu trước đó** | Công việc cá nhân lặp lại. | Người dùng tưởng đang xem mặc định tổ chức; có thể lệch kỳ đã chốt. |

**Không tự lùi bộ lọc** từ tháng người dùng chọn sang tháng gần nhất có dữ liệu mà không báo rõ. Nếu người dùng chọn tháng 11 chưa đủ dữ liệu, thông điệp phải nói **tháng 11 chưa đủ**, không âm thầm hiển thị số tháng 10 dưới tiêu đề tháng 11.

### 5.3. Cách đặt quy tắc cụ thể

Một đặc tả đủ rõ:

~~~text
time_zone: Asia/Ho_Chi_Minh
default_period: latest COMPLETE calendar month
period_start: 00:00:00 ngày đầu tháng
period_end: trước 00:00:00 ngày đầu tháng kế tiếp
event_date_field: paid_at_local
fallback_if_no_COMPLETE_period: show NOT_YET_RECEIVED state
user_selected_incomplete_period: keep selection; mark PARTIAL
comparison_period: previous COMPLETE month with compatible definition
data_cutoff_label: source as-of + last validated/published timestamp
~~~

Cách mô tả **khoảng nửa mở** [đầu kỳ, đầu kỳ sau) giúp tránh sai lệch do bản ghi có mili giây cuối ngày và dễ thống nhất khi phân vùng dữ liệu. Khi kho lưu thời gian UTC nhưng báo cáo dùng ngày địa phương, chuyển múi giờ **trước khi phân loại ngày báo cáo** theo quy tắc đã duyệt.

## 6. Bộ lọc mặc định phải tôn trọng cả nghiệp vụ và quyền truy cập

### 6.1. “Tất cả” có nghĩa trong phạm vi nào?

Một trưởng vùng Bắc được phép xem hai cửa hàng; ban điều hành được phép xem ba cửa hàng. Cùng một tùy chọn **“Tất cả cửa hàng”** cần hiểu là **“Tất cả cửa hàng trong phạm vi tài khoản được phép truy cập”**, không phải một cơ chế mở quyền rộng hơn.

**Tầng bảo mật nguồn/warehouse/semantic model** phải thực thi quyền phù hợp. **Ẩn lựa chọn trong giao diện không phải cơ chế bảo mật đầy đủ.** Người dùng có thể truy cập dữ liệu qua URL, export hoặc một truy vấn khác nếu tầng dữ liệu cấp quyền quá rộng.

### 6.2. Hành vi khi bộ lọc có nhiều cấp

Ví dụ quan hệ:

~~~mermaid
flowchart LR
    A["Vai trò / vùng được phép"] --> B["Danh sách cửa hàng được phép"]
    B --> C["Chọn một hoặc nhiều cửa hàng"]
    C --> D["KPI, biểu đồ và bảng chi tiết"]
    E["Kỳ đã chọn"] --> D
    F["Trạng thái đơn theo định nghĩa KPI"] --> D
~~~

Quy tắc nên được viết minh bạch:

1. Khi đổi **vùng**, danh sách **cửa hàng có thể chọn** được cập nhật trong **phạm vi quyền đã cấp**.
2. Nếu cửa hàng đang chọn không còn thuộc vùng mới, thiết kế phải quyết định **xóa lựa chọn đó và thông báo**, hay **giữ lựa chọn nhưng cho trạng thái không phù hợp**. Không để bộ lọc ẩn làm mất số liệu âm thầm.
3. Khi bấm một cột trên biểu đồ, cần biết các visual khác sẽ **lọc**, **highlight**, **không thay đổi** hay **mở drill-through**.
4. Khi chọn lại “Tất cả”, phải rõ có bao gồm những cửa hàng **không phát sinh đơn** nhưng vẫn thuộc phạm vi báo cáo không.
5. Khi thực hiện **Reset**, chỉ trở về mặc định có quyền; không tự reset quyền của tài khoản.

### 6.3. Lưu trạng thái bộ lọc

Nên phân biệt:

- **Organizational default:** trạng thái chuẩn đã được chủ báo cáo duyệt.
- **Personal saved view:** bộ lọc cá nhân đã lưu của người dùng.
- **Deep link/bookmark:** trạng thái được truyền trong một đường dẫn hoặc bookmark.
- **Session state:** lựa chọn tạm thời trong phiên đang dùng.

Nếu khôi phục bộ lọc cá nhân, cần hiển thị dấu hiệu như **“Đang xem chế độ cá nhân”** và cho phép về mặc định tổ chức. Khi quyền truy cập thay đổi, lựa chọn đã lưu phải được **kiểm tra lại với quyền hiện tại** trước khi áp dụng. Không sử dụng URL chứa dữ liệu nhạy cảm hoặc token truy cập.

## 7. Tình huống xuyên suốt: báo cáo bán lẻ theo tháng

### 7.1. Mô tả và dữ liệu giả định

Một doanh nghiệp giả định vận hành ba cửa hàng:

| MaCH | Vùng | Vai trò có thể xem (minh họa) |
|---|---|---|
| HN1 | Bắc | Trưởng vùng Bắc, ban điều hành |
| HN2 | Bắc | Trưởng vùng Bắc, ban điều hành |
| DN1 | Trung | Trưởng vùng Trung, ban điều hành |

**Mốc đang xem báo cáo:** 07:30 ngày **03/11/2026** theo giờ Việt Nam.

**Kỳ tháng 10/2026** đã được chốt và kiểm tra đầy đủ lúc 06:30 ngày 02/11/2026. **Tháng 11/2026** còn đang diễn ra và dữ liệu một cửa hàng chưa được gửi; các số hiện có của tháng 11 chỉ là dữ liệu **tạm**, không phải số chốt.

**Đơn vị tiền:** VND. **Số đơn** là số đơn thanh toán hợp lệ theo một định nghĩa thống nhất của ví dụ. Các số tiền là **giá trị thuần vận hành**, không tự động được hiểu là doanh thu kế toán.

| MaCH | Kỳ | Số đơn | Giá trị thuần (VND) | Trạng thái nguồn |
|---|---|---:|---:|---|
| HN1 | 2026-10 | 120 | 180.000.000 | COMPLETE |
| HN2 | 2026-10 | 0 | 0 | ZERO_CONFIRMED |
| DN1 | 2026-10 | 40 | 60.000.000 | COMPLETE |
| HN1 | 2026-11 | 90 | 126.000.000 | PARTIAL |
| HN2 | 2026-11 | — | — | NOT_YET_RECEIVED |
| DN1 | 2026-11 | 50 | 75.000.000 | PARTIAL |

Giả định **ZERO_CONFIRMED** tại HN2 tháng 10 được xác nhận bằng bảng kiểm soát phạm vi/kỳ: dữ liệu đã đối soát hoàn chỉnh và thực tế không có đơn hợp lệ. Dấu **—** ở tháng 11 của HN2 là **chưa biết**, không phải số 0.

### 7.2. Hành vi mặc định đúng

Khi ban điều hành mở trang “Kết quả bán hàng tháng” lúc 07:30 ngày 03/11/2026:

- **Kỳ mặc định:** tháng 10/2026, vì là **tháng đã chốt gần nhất**.
- **Phạm vi:** ba cửa hàng được phép xem.
- **Tổng số đơn:** 120 + 0 + 40 = **160 đơn**.
- **Tổng giá trị thuần:** 180.000.000 + 0 + 60.000.000 = **240.000.000 VND**.
- **AOV toàn kỳ:** 240.000.000 / 160 = **1.500.000 VND/đơn**.
- **Cửa hàng HN2:** số đơn **0**, giá trị thuần **0 VND**, **AOV = N/A** vì mẫu số bằng 0.
- **Nhãn dữ liệu:** “Kỳ 10/2026 — đã chốt; dữ liệu kiểm tra đến 31/10/2026; công bố 02/11/2026 06:30”.

Cùng trang, **trưởng vùng Bắc** chỉ được xem HN1 và HN2. “Tất cả cửa hàng” đối với người này là **hai cửa hàng thuộc Bắc**:

~~~text
Vùng Bắc, tháng 10/2026:
  Số đơn = 120 + 0 = 120
  Giá trị thuần = 180.000.000 + 0 = 180.000.000 VND
  AOV = 180.000.000 / 120 = 1.500.000 VND/đơn

Toàn doanh nghiệp, tháng 10/2026:
  Số đơn = 160
  Giá trị thuần = 240.000.000 VND
~~~

Không được dùng tiêu đề **“Doanh thu toàn công ty”** cho một tài khoản chỉ có quyền vùng Bắc, vì 180 triệu không phải 240 triệu. Có thể ghi **“Tổng trong phạm vi được phép”** và mô tả phạm vi theo chính sách, tránh lộ thông tin về dữ liệu không được xem.

### 7.3. Người dùng chọn tháng 11/2026

Trong tháng 11, dữ liệu HN1 và DN1 đã có nhưng chưa chốt, HN2 chưa gửi:

~~~text
Dữ liệu đã nhận (không phải tổng đủ kỳ):
  Đơn = 90 + 50 = 140
  Giá trị thuần = 126.000.000 + 75.000.000
                = 201.000.000 VND
  Phạm vi đã có dữ liệu = 2/3 cửa hàng
  Tháng = đang diễn ra, chưa chốt
~~~

Ứng dụng có thể **cho phép xem số tạm** nếu nghiệp vụ cần, nhưng phải:

1. Giữ đúng lựa chọn **2026-11** thay vì tự chuyển về tháng 10.
2. Hiển thị **“Tháng 11 — chưa chốt; mới có số liệu của 2/3 cửa hàng”**.
3. Không đặt **201.000.000 VND** dưới nhãn “Tổng doanh thu tháng 11 của toàn công ty”.
4. Nếu hiện KPI, dùng nhãn **“Tổng số đã nhận — tạm thời”**; hoặc ẩn KPI tổng chính thức cho tới khi đủ dữ liệu.
5. Đối với HN2, hiển thị **“Chưa nhận dữ liệu”**, không điền **0**.
6. Không tự tính mức tăng trưởng từ **240 triệu tháng 10 (cả tháng)** sang **201 triệu tháng 11 (chưa đủ kỳ)** như một so sánh tháng hoàn chỉnh.
7. Nếu có chế độ so sánh MTD, phải chọn cùng mốc ngày cho kỳ đối chiếu và xác nhận nguồn có đủ dữ liệu; không trộn với số cả tháng.

Số **201 triệu VND** có thể giúp theo dõi tiến độ nhập liệu, nhưng **không đủ để kết luận** rằng doanh thu tháng 11 giảm so với tháng 10.

### 7.4. Người dùng chọn HN2, tháng 10 và tháng 11

| Lựa chọn | Hiển thị số đơn | Hiển thị AOV | Thông điệp |
|---|---:|---|---|
| HN2, 2026-10 | **0** | **N/A** | “Kỳ đã chốt; không có đơn hợp lệ để tính AOV.” |
| HN2, 2026-11 | **—** | **—** | “Chưa nhận dữ liệu kỳ này từ cửa hàng.” |
| DN1 với tài khoản trưởng vùng Bắc | **Không có truy cập** | **Không có truy cập** | “Bạn không có quyền xem nội dung đã yêu cầu.” |
| HN1, kỳ tháng 12/2026 khi mốc báo cáo là 03/11 | **Không áp dụng cho kỳ tương lai** | **—** | “Kỳ được chọn chưa bắt đầu.” |

Tùy chính sách, **DN1** có thể không xuất hiện trong danh sách chọn của người vùng Bắc; nếu người dùng cố nhập URL chứa mã DN1, tầng dữ liệu vẫn phải **từ chối truy cập**, không trả dữ liệu hoặc một lỗi có nội dung làm lộ số liệu.

## 8. Quy tắc phản hồi theo trạng thái ở cấp KPI, biểu đồ và bảng

### 8.1. KPI card

Một KPI card nên tách ba lớp:

1. **Giá trị** (240 triệu VND, 0 đơn, hoặc dấu chưa có số).
2. **Nhãn phạm vi** (tháng 10/2026, cửa hàng/vùng, đơn vị).
3. **Trạng thái dữ liệu** (đã chốt, tạm, trễ, không tính được, lỗi).

Ví dụ:

| Trạng thái | Giá trị KPI | Mô tả phụ | Hành động phù hợp |
|---|---|---|---|
| COMPLETE | 240 triệu VND | Tháng 10; đã chốt | Xem chi tiết/so sánh. |
| ZERO_CONFIRMED | 0 đơn | Đã chốt; không phát sinh đơn hợp lệ | Xem tiêu chí lọc. |
| NOT_APPLICABLE | N/A | Không có mẫu số để tính tỷ lệ | Xem định nghĩa KPI. |
| PARTIAL | — hoặc “201 triệu (tạm)” | Chưa chốt, đủ dữ liệu 2/3 cửa hàng | Xem phạm vi đã nhận; quay về kỳ chốt. |
| STALE | Giá trị bản cuối có nhãn cũ hoặc — | Chưa cập nhật theo lịch | Xem mốc dữ liệu và tình trạng làm mới. |
| QUERY_ERROR | — | Không tải được chỉ số | Thử lại; xem trạng thái nguồn. |
| ACCESS_DENIED | Không hiện số | Không có quyền | Liên hệ đầu mối quyền phù hợp. |

**Không tô màu đỏ cho mọi số 0** nếu 0 có thể là kết quả bình thường; màu cảnh báo phải dựa trên **ngưỡng nghiệp vụ** và trạng thái dữ liệu. Ngược lại, một ô trống do lỗi không được dùng kiểu hiển thị giống “0 tốt”.

### 8.2. Biểu đồ

Đối với đồ thị thời gian:

- **Zero đã xác minh:** có thể vẽ điểm/cột tại 0.
- **Thiếu dữ liệu/NULL:** nên tạo **khoảng trống** hoặc dấu biểu thị thiếu, không tự nối đường để giả như có giá trị.
- **Tháng chưa chốt:** nếu hiển thị, tách kiểu trình bày và ghi rõ “tạm thời”.
- **Không có kỳ nào hợp lệ sau lọc:** hiển thị empty state ở vùng biểu đồ, không chỉ để một canvas trắng.
- **Có dữ liệu nhưng tất cả giá trị bằng 0:** vẫn có thể vẽ trục ở mức 0 cùng ghi chú; không dùng thông báo “Không có dữ liệu”.
- **Không thể tải:** dùng trạng thái lỗi, không hiển thị biểu đồ rỗng như thể truy vấn đã thành công.
- **So sánh/đường mục tiêu:** nếu mục tiêu chưa cấu hình, không tự đặt mục tiêu = 0.

**Không nên dùng đường nội suy** qua kỳ thiếu dữ liệu, trừ khi chính sách phân tích cho phép và đồ thị **đánh dấu rõ số ước lượng**. Việc làm đầy dãy thời gian bằng 0 hoặc nội suy có thể thay đổi kết quả KPI và cần ghi thành quy tắc.

### 8.3. Bảng chi tiết

Một bảng trống vẫn nên giữ **tên cột, đơn vị, bộ lọc đang áp dụng và lý do trống** nếu không có rủi ro tiết lộ dữ liệu. Các hành động thường phù hợp:

- **Xóa bộ lọc riêng** hoặc **đặt lại bộ lọc** khi dữ liệu hợp lệ nhưng không có bản ghi khớp.
- **Chọn kỳ đã chốt gần nhất** khi kỳ được yêu cầu chưa có dữ liệu.
- **Xem định nghĩa chỉ số** khi phép tính không áp dụng.
- **Thử lại** khi lỗi mạng hoặc truy vấn tạm thời.
- **Liên hệ quản trị quyền** khi bị từ chối truy cập.
- **Mở trạng thái pipeline** nếu là người dùng có quyền vận hành.

Hành động sửa trạng thái chỉ nên được hiển thị khi **có thể thực hiện và người dùng được phép**. Không đưa nút “Thử lại” trên một dữ liệu bị cấm hoặc “Đặt lại lọc” như một cách né quyền truy cập.

## 9. Mẫu nội dung empty state có thể tái sử dụng

Một empty state hữu ích cần trả lời tối đa ba câu hỏi:

1. **Điều gì đang xảy ra?**
2. **Vì sao, ở mức chắc chắn hiện có?**
3. **Người dùng có thể làm gì tiếp theo?**

| Trạng thái | Tiêu đề gợi ý | Diễn giải và hành động |
|---|---|---|
| Bộ lọc không khớp | **Không có kết quả phù hợp** | “Không có bản ghi theo tháng và cửa hàng bạn chọn.” Hành động: **Xem bộ lọc / Đặt lại bộ lọc**. |
| Đã xác nhận bằng 0 | **Không phát sinh đơn hợp lệ** | “Kỳ đã chốt, số đơn bằng 0 theo định nghĩa chỉ số.” Hành động: **Xem tiêu chí tính**. |
| Nguồn chưa gửi | **Chưa nhận dữ liệu kỳ này** | “Nguồn chưa gửi số liệu đủ điều kiện.” Hành động: **Chọn kỳ đã chốt / Xem trạng thái cập nhật**. |
| Kỳ chưa hoàn chỉnh | **Dữ liệu đang được tổng hợp** | “Đã nhận 2/3 cửa hàng; chưa thể kết luận toàn công ty.” Hành động: **Xem phạm vi đã nhận**. |
| Chỉ số không áp dụng | **Không thể tính chỉ số** | “Số đơn bằng 0 nên AOV không xác định.” Hành động: **Xem định nghĩa AOV**. |
| Dữ liệu quá cũ | **Dữ liệu chưa được cập nhật đúng lịch** | “Đang dùng phiên bản đã kiểm tra cuối cùng.” Hành động: **Xem mốc dữ liệu / Báo sự cố**. |
| Không có quyền | **Không có quyền truy cập** | “Bạn không được phép xem mục này.” Hành động: **Liên hệ phụ trách quyền**. |
| Lỗi truy vấn | **Không thể tải báo cáo** | “Yêu cầu chưa hoàn tất. Chưa có kết quả mới.” Hành động: **Thử lại**. |
| Chưa cấu hình | **Báo cáo chưa sẵn sàng** | “Nguồn dữ liệu hoặc định nghĩa chỉ số chưa hoàn tất.” Hành động: **Liên hệ chủ báo cáo**. |

**Tránh lời giải thích không có bằng chứng.** Nếu công cụ chỉ biết truy vấn trả 0 dòng mà chưa biết nguyên nhân, đừng viết chắc chắn “Không có giao dịch” hoặc “Cửa hàng ngừng bán”. Có thể nói: **“Không có bản ghi phù hợp với lựa chọn hiện tại; chưa xác nhận đây là giá trị bằng 0.”**

## 10. Thiết kế quy trình xác định trạng thái nhất quán

Cùng một dataset có thể gặp **nhiều điều kiện**: truy vấn lỗi trong khi bản dữ liệu cuối đã cũ, hoặc có dữ liệu tạm nhưng nguồn chưa hoàn chỉnh. Cần quy tắc ưu tiên và cách biểu diễn **nhiều trạng thái đồng thời**.

### 10.1. Mô hình trạng thái ở hai chiều

Nên phân biệt:

- **Trạng thái yêu cầu (request state):** IDLE, LOADING, SUCCEEDED, FAILED, ACCESS_DENIED.
- **Trạng thái chất lượng/kỳ dữ liệu (data state):** COMPLETE, ZERO_CONFIRMED, PARTIAL, NOT_YET_RECEIVED, STALE, UNKNOWN.

Ví dụ, yêu cầu mới **FAILED** nhưng có bản đã kiểm tra cuối cùng từ hôm qua: **request state = FAILED**, **last published dataset state = COMPLETE nhưng STALE cho hiện tại**. Ứng dụng có thể tiếp tục hiển thị bản cũ **kèm cảnh báo rõ**, nhưng không được báo “đã cập nhật thành công”.

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu xem báo cáo"] --> B{"Có quyền truy cập?"}
    B -- "Không" --> C["ACCESS_DENIED — không trả dữ liệu"]
    B -- "Có" --> D["LOADING"]
    D --> E{"Truy vấn thành công?"}
    E -- "Không" --> F["ERROR — có thể xem bản cuối với nhãn STALE nếu được phép"]
    E -- "Có" --> G{"Chất lượng và phạm vi kỳ?"}
    G -- "Chưa gửi" --> H["NOT_YET_RECEIVED"]
    G -- "Chưa đủ" --> I["PARTIAL"]
    G -- "Đầy đủ" --> J{"Có giá trị/ý nghĩa?"}
    J -- "Bằng 0 đã xác minh" --> K["ZERO_CONFIRMED"]
    J -- "Không có mẫu số" --> L["NOT_APPLICABLE"]
    J -- "Có giá trị" --> M["COMPLETE — hiện KPI"]
    J -- "Bộ lọc không khớp" --> N["EMPTY_FILTER_RESULT"]
~~~

Sơ đồ mang tính **khái niệm**. Trong triển khai thật, tình huống “bộ lọc không khớp” cần xét **sau khi kiểm tra quyền và chất lượng**, bởi có thể không đủ cơ sở để phân biệt một tập trống với nguồn chưa có dữ liệu.

### 10.2. Quy tắc không làm lộ dữ liệu

Khi người dùng **không có quyền**, không nên trả về tổng, tên đối tượng, số hàng hay thông điệp cho phép suy đoán chi tiết về một tập dữ liệu nhạy cảm. Thông điệp và hành động có thể chung chung theo chính sách; việc kiểm tra quyền phải được thực thi tại tầng dữ liệu/ứng dụng, không chỉ bằng cách ẩn visual.

### 10.3. Quy tắc giữ bản dữ liệu cuối cùng

Nếu hệ thống giữ **last known good version**:

1. Chỉ dùng phiên bản đã qua kiểm tra chất lượng và được phép hiển thị cho tài khoản hiện tại.
2. Đặt nhãn **“Dữ liệu chốt đến …; lần làm mới mới nhất thất bại”** hoặc tương đương.
3. Không tự hiện số cũ dưới nhãn tháng mới; phải giữ đúng **kỳ và phạm vi** của phiên bản cũ.
4. Không dùng số cũ để kích hoạt cảnh báo nghiệp vụ thời gian thực nếu quy tắc cảnh báo yêu cầu dữ liệu mới.
5. Có log/cảnh báo cho người vận hành và thời hạn xử lý sự cố.
6. Khi quyền người dùng thay đổi, kiểm tra lại quyền trước khi cho xem bản lưu; không tái sử dụng cache vượt quyền.

## 11. Quy tắc chỉ số, mục tiêu và cảnh báo khi không có dữ liệu

### 11.1. Không nhầm “thiếu số liệu” với “không đạt mục tiêu”

Một KPI có thể có mục tiêu 100 triệu VND:

- **Thực tế = 0 VND, đã xác minh đầy đủ:** kết quả có thể là **không đạt**, nếu quy tắc mục tiêu áp dụng.
- **Thực tế = NULL do nguồn chưa gửi:** trạng thái là **chưa thể đánh giá**, không được tô đỏ 0% hoàn thành.
- **Thực tế = 80 triệu của kỳ chưa chốt:** không so trực tiếp với mục tiêu **cả kỳ 100 triệu** rồi kết luận chắc chắn chưa đạt.
- **Mục tiêu = NULL/chưa thiết lập:** tỷ lệ hoàn thành **không thể tính**.
- **Mục tiêu = 0:** phần trăm hoàn thành cần quy tắc riêng, không tự chia cho 0 hoặc hiển thị vô hạn.

### 11.2. Quy tắc hiển thị tỷ lệ

Với chỉ số tỷ lệ:

~~~text
IF actual_status != COMPLETE OR target_status != COMPLETE:
    achievement = BLANK
    state = "Chưa đủ điều kiện đánh giá"
ELSE IF target = 0:
    achievement = BLANK
    state = "Mục tiêu bằng 0; tỷ lệ không áp dụng"
ELSE:
    achievement = actual / target
    state = "Có thể đánh giá"
~~~

Không dùng 0 để thay BLANK khi hệ quả là chấm điểm nhân sự, đánh giá cửa hàng hoặc tạo cảnh báo tự động. Giao diện cần tách rõ **ngưỡng cảnh báo nghiệp vụ** với **cảnh báo chất lượng dữ liệu**.

### 11.3. Với dữ liệu tạm

Có thể quy định chỉ hiển thị **tiến độ tạm** và không đưa vào xếp hạng chính thức. Nếu vẫn cần so sánh theo tốc độ, phải đặt tên riêng như **MTD**, **cùng số ngày trong tháng trước**, hoặc **tốc độ trung bình mỗi ngày đủ dữ liệu** với quy tắc đã duyệt; không coi số nội suy hay dự phóng là actual.

## 12. Hành vi khi bộ lọc không có giá trị khớp

Các bộ lọc có thể tạo một **giao tập rỗng** dù từng bộ lọc riêng lẻ đều hợp lệ, ví dụ chọn **tháng không thuộc lịch sử** của một cửa hàng mới.

### 12.1. Không tự động làm điều người dùng không yêu cầu

Các cách phản hồi nên ưu tiên:

1. **Giữ nguyên lựa chọn** để người dùng nhìn thấy vì sao bảng trống.
2. Hiển thị **chip/tóm tắt bộ lọc** và số điều kiện đang áp dụng.
3. Cung cấp hành động **Xóa bộ lọc X** hoặc **Đặt lại tất cả về mặc định**.
4. Nếu có gợi ý kỳ có dữ liệu, ghi rõ rằng đó là **một lựa chọn khác**, cần người dùng chấp thuận.
5. Nếu lọc này ảnh hưởng báo cáo khác, mô tả hành vi tương tác.

**Không tự sửa bộ lọc** từ tháng 11 sang tháng 10 mà không thay đổi tiêu đề/điều kiện hiển thị, vì điều đó làm người dùng nghĩ họ đang xem tháng 11.

### 12.2. Bộ lọc và bảng tra cứu phụ thuộc

Nếu danh sách cửa hàng phụ thuộc bộ lọc vùng:

- Mặc định vùng có thể là phạm vi người dùng được phép.
- Các lựa chọn **không hợp lệ** có thể bị ẩn hoặc vô hiệu hóa theo quyết định UX và chính sách quyền.
- Khi một lựa chọn cũ trở nên không hợp lệ do đổi vùng, phải xử lý và thông báo rõ.
- Nếu người dùng yêu cầu một mã không được cấp quyền, không được dùng thông điệp giúp khẳng định mã đó tồn tại hoặc có dữ liệu hay không.
- Một bộ lọc “Tất cả” không bao gồm các thực thể đã bị loại bởi một **bộ lọc ẩn** trừ khi nhãn trình bày đúng phạm vi.

## 13. Loading, lỗi truy vấn và dữ liệu cũ

### 13.1. Loading phải khác zero

Khi người dùng đổi bộ lọc, nếu truy vấn cần thời gian:

- Có thể dùng skeleton/loading indicator trong vùng biểu đồ, giữ nhãn kỳ và bộ lọc đang được yêu cầu.
- Nếu giữ số cũ trong lúc tải, cần thể hiện **đang cập nhật cho lựa chọn mới**; không cho hiểu số cũ đã thuộc bộ lọc mới.
- Nên tránh làm thay đổi vị trí toàn bộ bố cục liên tục; giữ vùng có kích thước ổn định.
- Nếu người dùng đổi lựa chọn liên tiếp, cần tránh **phản hồi truy vấn cũ đến sau** ghi đè kết quả của lựa chọn mới.

### 13.2. Phân biệt lỗi

| Lỗi | Biểu hiện điển hình | Hành vi khuyến nghị |
|---|---|---|
| **Timeout/mất mạng** | Kết quả mới chưa tải được. | Báo lỗi tạm; cho thử lại nếu phù hợp, ghi dấu truy vấn. |
| **Hết hạn xác thực** | Token không còn hợp lệ. | Yêu cầu xác thực lại theo quy trình, không hiện số bí mật. |
| **Không đủ quyền** | Bị từ chối phạm vi dữ liệu. | Hiển thị ACCESS_DENIED; không dùng “Không có dữ liệu”. |
| **Schema/measure lỗi** | Trường đổi tên, công thức invalid. | Báo lỗi kỹ thuật cho vận hành, không tự điền 0. |
| **Pipeline chưa chạy** | Bảng đích không có phiên bản mới. | Hiển thị stale/not-yet-received theo trạng thái được xác minh. |
| **Refresh extract thất bại** | Kho dữ liệu có số mới nhưng bản extract chưa cập nhật. | Ghi rõ **phiên bản visual đang dùng**, không chỉ nhìn thời gian nguồn. |

Để người dùng không phải xử lý lỗi kỹ thuật, thông điệp giao diện nên đơn giản; chi tiết lỗi, mã run, trace ID được ghi vào log có quyền phù hợp cho nhóm vận hành. Không xuất dữ liệu cá nhân, token hay SQL nhạy cảm lên thông báo lỗi.

## 14. Đặc tả kỹ thuật: truyền trạng thái từ nguồn tới giao diện

Một dashboard không nên đoán nguyên nhân trống chỉ từ kết quả SUM/COUNT. Nên có metadata/cờ chất lượng được phát từ tầng dữ liệu đáng tin:

| Metadata | Ý nghĩa |
|---|---|
| dataset_version | Phiên bản dữ liệu đã được công bố hoặc đang ở vùng chờ. |
| report_period | Kỳ nghiệp vụ đang xem, với múi giờ và phạm vi rõ. |
| source_cutoff_at | Mốc dữ liệu thực sự đã nhận từ nguồn. |
| published_at | Thời điểm phiên bản dữ liệu được kiểm tra và công bố. |
| expected_entities | Số đối tượng cần có dữ liệu theo phạm vi nghiệp vụ. |
| received_entities | Số đối tượng đã có dữ liệu/đã xác minh trạng thái zero. |
| quality_status | COMPLETE, PARTIAL, NOT_YET_RECEIVED, FAILED hoặc quy tắc tương đương. |
| zero_evidence | Bằng chứng trạng thái ZERO_CONFIRMED theo đối tượng/kỳ. |
| refresh_status | Kết quả làm mới model/extract hoặc lần truy vấn mới nhất. |
| permission_scope | Phạm vi được phép xem đã thực thi ở tầng có thẩm quyền. |
| metric_definition_version | Phiên bản KPI và quy tắc lọc đang dùng. |

**Dữ liệu đích và dữ liệu trạng thái kiểm soát phải cùng kỳ và cùng phiên bản.** Nếu KPI đọc số 2026-11 nhưng quality flag thuộc 2026-10, giao diện có thể hiển thị sai “đã chốt”.

### 14.1. SQL minh họa cho việc không biến NULL thành 0

Giả sử có bảng tổng hợp **fact_store_month** với một dòng cho mỗi cửa hàng–tháng đã có số, bảng kiểm soát **store_month_control** có trạng thái mỗi cửa hàng–tháng, và danh sách cửa hàng được phép đã được thực thi bằng view bảo mật/RLS. SQL dưới đây chỉ để diễn giải **nguyên tắc**:

~~~sql
-- Ví dụ cú pháp kiểu PostgreSQL. Biến :month_key là ngày đầu tháng.
-- allowed_store_view phải thực sự thực thi phạm vi quyền tại tầng dữ liệu.
SELECT
    s.store_id,
    c.month_key,
    c.quality_status,
    CASE
        WHEN c.quality_status = 'ZERO_CONFIRMED' THEN 0
        WHEN c.quality_status = 'COMPLETE'
             AND f.store_id IS NOT NULL THEN f.orders_count
        ELSE NULL
    END AS orders_for_display,
    CASE
        WHEN c.quality_status = 'ZERO_CONFIRMED' THEN 0
        WHEN c.quality_status = 'COMPLETE'
             AND f.store_id IS NOT NULL THEN f.net_sales_vnd
        ELSE NULL
    END AS net_sales_for_display
FROM allowed_store_view AS s
LEFT JOIN store_month_control AS c
  ON s.store_id = c.store_id
 AND c.month_key = :month_key
LEFT JOIN fact_store_month AS f
  ON f.store_id = s.store_id
 AND f.month_key = :month_key;
~~~

**Giới hạn quan trọng của ví dụ:**

- Bảng kiểm soát phải cho biết **cửa hàng/kỳ nào thực sự có đủ dữ liệu**. Không có dòng ở bảng kiểm soát thì vẫn phải xem là **chưa xác định**, không tự 0.
- Trường hợp **COMPLETE nhưng thiếu fact** hoặc **ZERO_CONFIRMED nhưng fact có giá trị khác 0** là lỗi đối soát, phải đánh dấu và xử lý thay vì lặng lẽ dùng một giá trị hiển thị có vẻ hợp lệ.
- Điều kiện quyền **không được xác định chỉ từ biến truyền từ giao diện**. Cần view, row-level security hoặc cơ chế truy cập đã được kiểm chứng; SQL này không thay thế thiết kế bảo mật.
- Với kỳ chưa chốt, số tạm cần được lấy và hiển thị theo **một chế độ/measure riêng**, không trộn với số đã kiểm tra của kỳ COMPLETE.
- Nếu có tình trạng tải cache, phải kiểm tra phiên bản metadata khớp với phiên bản số liệu.

### 14.2. Hợp đồng hiển thị (presentation contract)

Có thể mô tả một thành phần KPI bằng logic:

~~~text
Inputs:
    metric_id, scope, period, value, numerator, denominator,
    data_status, refresh_status, source_cutoff, dataset_version

Rules:
    1. Authorize scope before returning any restricted data.
    2. If query failed: show ERROR; optionally label last approved version.
    3. If data_status is NOT_YET_RECEIVED: show pending, not zero.
    4. If data_status is PARTIAL: show provisional information only.
    5. If data_status is COMPLETE and metric is a ratio:
           if denominator == 0: show N/A
           else: show numerator / denominator
    6. If data_status is ZERO_CONFIRMED and metric allows zero:
           show 0 with verified coverage information.
    7. If value is unknown: show UNKNOWN, not fabricated zero.
    8. Always show selected period, units and data cutoff.
~~~

Đây là **quy tắc sản phẩm**, không phải thuật toán duy nhất. Một nguồn dữ liệu có thể cung cấp thêm các trạng thái khác; mỗi trạng thái phải có hành vi và tiêu chí kiểm chứng rõ.

## 15. Thiết kế trải nghiệm nhất quán và có khả năng tiếp cận

### 15.1. Không chỉ dùng màu để biểu thị trạng thái

Một chấm màu vàng hoặc biểu đồ mờ không đủ cho người dùng khó phân biệt màu hoặc khi báo cáo in đen trắng. Nên dùng **văn bản rõ nghĩa**: “Đã chốt”, “Tạm thời”, “Chưa nhận dữ liệu”, “Không thể tính chỉ số”, “Lỗi cập nhật”. Có thể dùng icon/kiểu nét bổ trợ, nhưng **không thay thế thông điệp**.

### 15.2. Chú ý người dùng bàn phím và trình đọc màn hình

- Thành phần trạng thái phải có nhãn có thể đọc được, không phụ thuộc tooltip chỉ hiện khi hover chuột.
- Khi một visual đổi từ loading sang lỗi, trạng thái quan trọng nên được thông báo một cách phù hợp với cơ chế trợ năng của nền tảng.
- Nút “Đặt lại bộ lọc”, “Thử lại”, “Xem kỳ đã chốt” cần tên hành động rõ và điều khiển được bằng bàn phím khi nền tảng hỗ trợ.
- Biểu đồ không có dữ liệu cần có **mô tả văn bản**, không chỉ một vùng trắng.
- Bố cục không nên nhảy vị trí khi loading/error đến mức người dùng mất điểm đang tập trung.

### 15.3. Thiết kế bản xuất dữ liệu

Một bản **PDF, Excel, CSV hoặc ảnh dashboard** được chia sẻ có thể mất các nhãn tương tác và tooltip. Vì vậy, nếu bản xuất có số liệu, nên kèm **kỳ báo cáo, phạm vi, đơn vị, trạng thái chốt, ngày cập nhật và phiên bản KPI** ở vị trí có thể nhìn thấy trong tài liệu. Bản xuất từ trạng thái **PARTIAL** phải ghi rõ tạm thời, không đổi nhãn thành báo cáo chính thức.

Nếu xuất một bảng rỗng, cần quy định rõ nên xuất **tiêu đề + ghi chú không có dữ liệu/không thể tải**, hay không cho xuất tùy loại lỗi; không gửi tệp trống khiến người nhận tự suy diễn là doanh thu 0.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Mặc định **tháng hiện tại** cho báo cáo đánh giá KPI chính thức. | Số chưa chốt bị đem so với cả tháng trước. | Mặc định kỳ hoàn chỉnh gần nhất, có chế độ MTD riêng. |
| Mở báo cáo với bộ lọc cá nhân cũ nhưng không ghi nhãn. | Người dùng tưởng số là mặc định công ty. | Chỉ rõ chế độ đã lưu; cung cấp “Về mặc định tổ chức”. |
| Dùng “Tất cả” mà không nói phạm vi quyền. | Người dùng hiểu nhầm số vùng là số toàn công ty. | Ghi phạm vi được phép, thực thi RLS và kiểm tra bản xuất. |
| Dùng SQL COALESCE(NULL,0) cho mọi trường. | Nguồn chưa gửi bị báo thành 0. | Chỉ dùng 0 khi có bằng chứng zero và quy tắc đã duyệt. |
| KPI tỷ lệ có mẫu số 0 hiển thị 0%. | Chỉ số không xác định bị hiểu là hiệu suất thấp. | BLANK/N/A với giải thích mẫu số bằng 0. |
| Lỗi truy vấn bị hiện như “Không có kết quả”. | Người dùng hiểu lầm kinh doanh không phát sinh. | Tách ERROR khỏi EMPTY và ghi trạng thái làm mới. |
| Giữ số cũ nhưng gắn tiêu đề kỳ mới. | Số của tháng trước bị dùng cho tháng mới. | Hiện đúng kỳ/version và cảnh báo dữ liệu cũ. |
| Tự lùi bộ lọc đến kỳ có dữ liệu không báo. | Quyết định dựa trên kỳ khác ý định người xem. | Giữ lựa chọn, cho gợi ý chuyển kỳ có xác nhận. |
| Top 10 bị ghi thành “Tất cả cửa hàng”. | Người dùng suy tổng hoặc xếp hạng sai. | Hiển thị Top N và quy tắc chọn/sắp xếp. |
| Chart để trắng khi thiếu dữ liệu. | Không phân biệt lỗi, lọc rỗng hay đang tải. | Empty state có nguyên nhân và hành động phù hợp. |
| Bỏ qua chất lượng khi có số liệu tạm. | Tổng tạm được diễn giải là tổng cuối. | Ghi coverage, as-of, nhãn tạm và hạn chế so KPI. |
| Báo quyền bị từ chối kèm thông tin “không có đơn tại mã X”. | Có thể làm lộ sự tồn tại/phạm vi dữ liệu. | Thông báo quyền chung, không tiết lộ thông tin nhạy cảm. |
| Chỉ kiểm thử bộ lọc mặc định với tài khoản quản trị. | Không phát hiện lỗi RLS/vùng trống/tài khoản hạn chế. | Kiểm thử nhiều vai trò, phạm vi và tình huống biên. |
| Không tách lỗi **nguồn** và **refresh visual**. | Giao diện trông mới dù đang dùng extract cũ. | Hiển thị source cutoff, published_at và refresh status. |

## 17. Ma trận kiểm thử trạng thái trước nghiệm thu

Đặc tả phải chuyển thành các **test case có điều kiện đầu vào và kết quả mong đợi**.

| ID | Điều kiện kiểm thử | Kết quả bắt buộc |
|---|---|---|
| T01 | Ban điều hành mở lần đầu tại mốc 03/11/2026 07:30. | Kỳ mặc định 10/2026, số đơn 160, giá trị 240 triệu VND; có nhãn đã chốt. |
| T02 | Trưởng vùng Bắc chọn “Tất cả cửa hàng”. | Chỉ HN1, HN2; 120 đơn, 180 triệu VND; không hiển thị DN1. |
| T03 | HN2 tháng 10 đã được xác minh không có đơn. | 0 đơn, 0 VND; AOV N/A và có giải thích. |
| T04 | HN2 tháng 11 chưa gửi dữ liệu. | Chưa nhận dữ liệu; không hiển thị 0 hoặc AOV = 0. |
| T05 | Ban điều hành tự chọn tháng 11. | Giữ bộ lọc 11/2026, hiện trạng thái PARTIAL; không so cả tháng 10 như kỳ tương đương. |
| T06 | Tài khoản Bắc yêu cầu dữ liệu DN1 bằng URL/bookmark. | Tầng bảo mật từ chối; không tiết lộ số liệu hoặc metadata nhạy cảm. |
| T07 | Bộ lọc hợp lệ nhưng không có dòng khớp trên kỳ hoàn chỉnh. | EMPTY_FILTER_RESULT; giữ bộ lọc và cung cấp hành động đặt lại. |
| T08 | Query timeout/mất mạng. | Hiện ERROR; không thay bằng 0; có thử lại nếu phù hợp. |
| T09 | Refresh thất bại nhưng có bản đã kiểm tra cũ. | Nếu được phép, giữ bản cũ với **kỳ, version và stale label**; không coi là hiện tại. |
| T10 | Visual chưa hoàn tất tải. | Loading indicator; kết quả cũ không bị gắn nhầm bộ lọc mới. |
| T11 | KPI có mẫu số bằng 0 trên dữ liệu đầy đủ. | N/A/BLANK có diễn giải; không chia 0. |
| T12 | Mục tiêu chưa được cấu hình. | Không tính % hoàn thành; thông báo thiếu mục tiêu. |
| T13 | Người dùng đổi vùng làm cửa hàng đang chọn không còn hợp lệ. | Hành vi clear/giữ theo đặc tả, có tín hiệu rõ; các visual nhất quán. |
| T14 | Người dùng mở bookmark cá nhân sau khi bị thu hồi quyền cửa hàng. | Kiểm tra quyền hiện tại; không lấy quyền cũ từ cache. |
| T15 | Xuất Excel/PDF từ chế độ PARTIAL. | Nhãn “tạm thời”, kỳ, phạm vi, đơn vị và as-of được giữ. |
| T16 | Mốc nguồn và metadata trạng thái khác phiên bản. | Không công bố như dữ liệu COMPLETE; cảnh báo kiểm tra phiên bản. |

### 17.1. Tiêu chí nghiệm thu định lượng và định tính

Một ví dụ **acceptance criteria**:

1. **100%** KPI chính thức trên trang chỉ hiển thị khi dataset đạt trạng thái công bố phù hợp; dữ liệu tạm phải có nhãn tạm và quyền dùng rõ.
2. **100%** mẫu số bằng 0 của các KPI tỷ lệ được xử lý thành **không áp dụng/BLANK**, không sinh số sai.
3. Không có trường hợp thiếu dữ liệu nguồn bị tự chuyển thành doanh thu/số đơn **0** khi chưa xác minh.
4. Bản export giữ được thông tin **kỳ, phạm vi, đơn vị, trạng thái và mốc cập nhật**.
5. Mọi tài khoản thử nghiệm chỉ thấy dữ liệu trong **phạm vi quyền được cấp**, kể cả qua filter, URL và export.
6. Khi truy vấn lỗi, người dùng thấy **thông điệp đúng loại lỗi** và có hành động xử lý hợp lệ.
7. Số liệu mẫu T01–T05 được đối soát với bảng dữ kiện; khi lỗi một điều kiện quan trọng, không phê duyệt phát hành.

Các tỷ lệ kiểm thử 100% ở đây là **tiêu chí hoàn thành danh sách ca kiểm thử bắt buộc**, không phải tuyên bố hệ thống không bao giờ lỗi. Với sản phẩm thực tế cần bổ sung kiểm thử dữ liệu lớn, hiệu năng, trợ năng và hành vi trên thiết bị sử dụng.

## 18. Quy trình phối hợp để viết đặc tả mặc định

### Bước 1 — Bắt đầu từ quyết định của người xem

Nêu ai dùng báo cáo, hành động nào cần làm, mốc giờ nào cần số và những trạng thái nào có thể gây quyết định sai. Ví dụ: “Trưởng vùng quyết định cửa hàng cần can thiệp trước họp 08:00, chỉ dùng số tháng đã chốt.”

### Bước 2 — Chốt ngữ nghĩa KPI và điều kiện đủ dữ liệu

Xác định **độ hạt, nguồn, công thức, thời gian chốt, phạm vi quyền, mẫu số và quy tắc xác nhận zero**. Nếu chưa biết vì sao dữ liệu thiếu, không thể tự thiết kế thông điệp khẳng định quá mức.

### Bước 3 — Viết bảng trạng thái và hành vi

Với từng trạng thái, ghi **điều kiện vào, nhãn, cách hiển thị số, hành động, người cần nhận cảnh báo**. Phân biệt lỗi tải với chất lượng dữ liệu, và tình trạng hiện tại với phiên bản cuối được duyệt.

### Bước 4 — Chốt mặc định và tương tác

Viết quy tắc cho **time, scope, filters, sort, drill, cross-filter, saved view, reset**. Dùng ví dụ người dùng quyền khác nhau, cửa hàng mới, kỳ thiếu và dữ liệu tương lai để phát hiện quy tắc chưa đủ rõ.

### Bước 5 — Tạo bộ số kiểm chứng và thử đa vai trò

Dùng bộ dữ liệu có **zero thật, NULL, chưa gửi, kỳ tạm, dữ liệu cũ, lỗi truy vấn và người dùng bị hạn chế quyền**. Kiểm thử các tổ hợp theo ma trận, cả hình thức xuất báo cáo.

### Bước 6 — Công bố và theo dõi

Gắn **chủ báo cáo, phiên bản đặc tả, ngày hiệu lực, nguồn và mốc refresh**. Sau triển khai, theo dõi các câu hỏi “Tại sao không có dữ liệu?”, số lần reset filter, lỗi truy vấn và tần suất dữ liệu trễ để cải tiến. Không thay mặc định quan trọng mà không thông báo cho người đang dựa vào kết quả.

## 19. Bài tập vận dụng độc lập

**Tình huống:** Một dashboard theo dõi giá trị đơn thanh toán hợp lệ cho hai điểm bán **S1** và **S2** trong tháng 01 và 02 năm 2026. Giá trị là **triệu VND**, mỗi dòng biểu thị **một điểm bán × một tháng**. Bộ phận vận hành xác nhận tháng 01 đã chốt; tháng 02 mới có số của S1 và chưa đủ kỳ.

| Điểm bán | Kỳ | Số đơn | Giá trị thuần (triệu VND) | Trạng thái |
|---|---|---:|---:|---|
| S1 | 2026-01 | 40 | 60 | COMPLETE |
| S2 | 2026-01 | 0 | 0 | ZERO_CONFIRMED |
| S1 | 2026-02 | 30 | 48 | PARTIAL |
| S2 | 2026-02 | — | — | NOT_YET_RECEIVED |

**Giả định bổ sung:**

- Định nghĩa **AOV = tổng giá trị thuần / tổng số đơn**, đơn vị triệu VND/đơn.
- Mặc định báo cáo phục vụ họp đánh giá **kỳ hoàn chỉnh gần nhất**.
- Người quản lý S1 được xem **chỉ S1**, ban điều hành được xem cả S1 và S2.
- Chọn bộ lọc **tháng 03/2026**, khi kỳ đó chưa bắt đầu tại thời điểm xem, không được tự chuyển về tháng 02.
- Nếu yêu cầu dữ liệu lỗi, giao diện có thể giữ phiên bản đã duyệt cuối cùng với cảnh báo stale, nhưng không được coi là kết quả mới.

**Yêu cầu:**

1. Chọn kỳ mặc định và tính **tổng số đơn, giá trị thuần và AOV toàn bộ** cho ban điều hành.
2. Với **S2 tháng 01**, nên hiển thị số đơn, giá trị thuần và AOV như thế nào? Vì sao?
3. Với **tháng 02**, tính **tổng số đã nhận** nhưng giải thích vì sao không được gọi là tổng doanh nghiệp của tháng.
4. Với người quản lý **S1**, “Tất cả điểm bán” là tập nào? Có được nhìn thấy số S2 thông qua bộ lọc URL không?
5. Đề xuất thông điệp/hành động cho ba tình huống: **bộ lọc không khớp**, **nguồn chưa gửi**, **truy vấn lỗi**.
6. Nêu ba trường metadata cần xuất cùng báo cáo và ít nhất bốn ca kiểm thử hành vi trước phát hành.
7. Nếu có mục tiêu tháng 02 là **100 triệu VND** cho cả công ty, có nên báo “hoàn thành 48%” như kết quả cuối chưa? Nêu cách trình bày thay thế.

### Gợi ý tự đối chiếu

1. **Mặc định tháng 01/2026.** Ban điều hành: số đơn = 40 + 0 = **40**, tổng giá trị thuần = 60 + 0 = **60 triệu VND**; AOV = 60/40 = **1,5 triệu VND/đơn**.
2. **S2 tháng 01:** đơn **0**, thuần **0** vì đã xác nhận; **AOV = N/A** vì mẫu số bằng 0, không phải AOV 0.
3. **Tháng 02:** mới nhận S1 = **30 đơn, 48 triệu VND**, chỉ 1/2 điểm bán và chưa chốt. Có thể ghi **“Giá trị đã nhận: 48 triệu VND (tạm, 1/2 điểm bán)”**, không được coi là **tổng doanh nghiệp đủ kỳ**. Không thay S2 chưa gửi bằng 0.
4. Với người quản lý S1, “Tất cả” chỉ là **S1 được phép xem**. Tầng dữ liệu phải chặn truy vấn S2 khi người này sửa URL, không chỉ ẩn nút.
5. **Bộ lọc không khớp:** “Không có bản ghi phù hợp” + xem/đặt lại bộ lọc. **Chưa gửi:** “Chưa nhận đủ dữ liệu” + chọn kỳ chốt/xem trạng thái cập nhật. **Lỗi:** “Không thể tải báo cáo” + thử lại/liên hệ phụ trách; không hiện 0.
6. Có thể dùng **report_period**, **source_cutoff_at**, **dataset_version**, **quality_status**, **published_at**, **permission_scope**. Kiểm thử: mặc định đúng kỳ, zero/N/A, partial không hiện tổng chính thức, quyền S1, lỗi/refresh, export giữ nhãn trạng thái.
7. **Không.** 48/100 = **48%** chỉ là tỷ số giữa **giá trị đã nhận tạm** và **mục tiêu toàn tháng**, không phải tỷ lệ hoàn thành kết quả cuối của công ty. Nếu cần hiển thị, đặt nhãn **“48% mục tiêu dựa trên phần dữ liệu đã nhận (1/2 điểm bán, chưa chốt)”**, đồng thời cân nhắc ẩn chỉ số chính thức cho tới khi dữ liệu đầy đủ; không dùng tỷ số này để chấm KPI cuối kỳ.

## 20. Checklist giao bài thiết kế báo cáo

- [ ] Đã xác định **người dùng, quyết định, phạm vi quyền và hạn chót cần số**.
- [ ] Mặc định kỳ được viết thành quy tắc rõ ràng, ưu tiên dữ liệu đủ điều kiện cho mục đích.
- [ ] Bộ lọc “Tất cả” được hiểu trong **phạm vi đã cấp quyền**, không phải toàn doanh nghiệp nếu tài khoản không đủ quyền.
- [ ] Có quy tắc sắp xếp, top-N, bộ lọc tương tác, drill-down, reset, saved view và bookmark.
- [ ] Phân biệt **ZERO_CONFIRMED, EMPTY, NULL, N/A, PARTIAL, NOT_YET_RECEIVED, STALE, LOADING, ERROR, ACCESS_DENIED**.
- [ ] Không tự chuyển thiếu dữ liệu thành 0; không lấy 0 thay cho tỷ lệ không xác định.
- [ ] Trạng thái tạm/trễ/lỗi có thông điệp và hành động được phép, không giả như dữ liệu đầy đủ.
- [ ] Không tự chuyển kỳ hoặc xóa lựa chọn của người dùng mà không có quy tắc và phản hồi rõ.
- [ ] KPI, biểu đồ, bảng và bản xuất giữ đúng **kỳ, phạm vi, đơn vị, trạng thái và mốc cập nhật**.
- [ ] Metadata chất lượng/công bố khớp **cùng phiên bản** với dữ liệu được hiển thị.
- [ ] Quyền được thực thi tại tầng có thẩm quyền, kể cả khi truy cập qua URL, cache và export.
- [ ] Thông điệp empty/error có khả năng tiếp cận: không chỉ dùng màu, tooltip hoặc khoảng trắng.
- [ ] Có ma trận kiểm thử cho vai trò, kỳ, zero thật, mẫu số 0, thiếu nguồn, truy vấn lỗi và bộ lọc rỗng.
- [ ] Người sở hữu và người phê duyệt đã chấp thuận **hành vi mặc định và xử lý ngoại lệ** trước khi phát hành.

**Ghi nhớ:** Trong báo cáo BI, **không có dữ liệu** là một nhóm trạng thái cần xác minh, không phải mặc định là **0**. Thiết kế tốt làm rõ **người dùng đang xem kỳ nào, phạm vi nào, dữ liệu đã chốt đến đâu, giá trị có thể tin cậy hay chưa và cần làm gì tiếp theo**. Khi những hành vi đó được quy định và kiểm thử nhất quán, Excel, Power BI, Tableau và Looker mới thực sự hỗ trợ quyết định kinh doanh thay vì tạo ra sự chắc chắn giả.
