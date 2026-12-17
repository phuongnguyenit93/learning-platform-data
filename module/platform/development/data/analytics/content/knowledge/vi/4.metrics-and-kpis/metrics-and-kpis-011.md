# Quản lý metric dictionary và thay đổi định nghĩa theo phiên bản

Trong **DATA_ANALYTICS**, nhóm phân tích chuyển câu hỏi kinh doanh thành chỉ số có thể đo, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm và dự báo, rồi đề xuất hành động có căn cứ. Mọi kết luận đều phụ thuộc vào câu hỏi tưởng như đơn giản: **“Chỉ số này được tính chính xác như thế nào, trên dữ liệu nào và theo định nghĩa có hiệu lực lúc nào?”**

Nếu hai dashboard cùng hiển thị “tỷ lệ chuyển đổi” nhưng một dashboard tính trên mọi phiên truy cập, còn dashboard kia loại bot và phiên nội bộ, chênh lệch không nhất thiết đến từ hoạt động kinh doanh. **Metric dictionary** (từ điển chỉ số) là nguồn tham chiếu thống nhất cho ý nghĩa, cách tính, trách nhiệm và lịch sử thay đổi của từng chỉ số. **Quản lý phiên bản** giúp giải thích được vì sao một kết quả trước và sau thay đổi khác nhau, thay vì âm thầm viết lại lịch sử.

Bài học thuộc chương **Chỉ số và KPI** tập trung vào việc thiết kế, vận hành và thay đổi định nghĩa chỉ số trong một hệ thống phân tích có thể kiểm toán. Các ví dụ sử dụng **dữ liệu giả định**, không đại diện cho số liệu của doanh nghiệp thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **metric**, **KPI**, **dimension**, **metric dictionary** và **semantic layer**.
2. Đặc tả một metric có tử số, mẫu số, đơn vị, đối tượng, grain, cửa sổ thời gian, bộ lọc, nguồn dữ liệu và chủ sở hữu.
3. Nhận diện thay đổi định nghĩa gây **đứt gãy chuỗi so sánh**; lựa chọn cách đánh phiên bản và ngày hiệu lực.
4. Thiết kế quy trình đề xuất, phê duyệt, đối soát song song, xuất bản, chuyển đổi và ngừng sử dụng phiên bản cũ.
5. Tái tính, so sánh và giải thích hai phiên bản KPI bằng dữ liệu minh họa và mã Python.
6. Lập danh mục kiểm tra để dashboard, thí nghiệm, báo cáo và mô hình dự báo không trộn lẫn các định nghĩa.

## 2. Những khái niệm nền tảng

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Metric** | Đại lượng được định nghĩa và tính theo một quy tắc nhất quán | Số lượt đặt thuê hoàn tất, tỷ lệ chuyển đổi phiên |
| **KPI** (*Key Performance Indicator*) | Metric được chọn để đánh giá tiến độ đạt một **mục tiêu kinh doanh** | Tỷ lệ chuyển đổi mục tiêu của luồng đặt thuê |
| **Dimension** | Trường dùng để phân nhóm hoặc lọc kết quả | Ngày, kênh thu hút, thiết bị, khu vực |
| **Grain** | Đơn vị cơ bản mà mỗi bản ghi hoặc phép tính đại diện | Một phiên truy cập; một đơn; một người dùng |
| **Metric dictionary** | Danh mục có cấu trúc mô tả ý nghĩa, công thức, nguồn, chủ sở hữu và phiên bản của metric | Mục từ định nghĩa “session_booking_conversion_rate” |
| **Semantic layer** | Lớp mô hình hóa, thực thi và cung cấp định nghĩa metric/dimension chung cho công cụ truy vấn, BI hoặc ứng dụng | Một mô hình cho dashboard và API gọi chung |
| **Lineage** | Đường đi phụ thuộc từ nguồn sự kiện đến metric và nơi sử dụng | Sự kiện phiên → bảng phiên chuẩn hóa → KPI → dashboard |

**Metric dictionary** mô tả và quản trị ý nghĩa của chỉ số; **semantic layer** có thể thực thi một phần hoặc toàn bộ định nghĩa đó. Không nên xem tài liệu mô tả là đủ nếu SQL trên dashboard vẫn tính khác định nghĩa đã duyệt.

Ví dụ: số phiên truy cập có thể là metric vận hành; khi được gắn với mục tiêu chất lượng kênh và ngưỡng kinh doanh, tỷ lệ chuyển đổi trở thành KPI. **Thay tên metric thành “KPI” không làm thay đổi công thức**; KPI bổ sung mục tiêu và trách nhiệm theo dõi.

### Vì sao tên hiển thị không đủ?

Hai biểu đồ cùng có tên **Conversion Rate** có thể khác nhau ở:

- **Đơn vị:** phiên truy cập, người dùng hay yêu cầu đặt thuê.
- **Tử số:** bắt đầu đặt, được xác nhận hay hoàn tất thuê.
- **Mẫu số:** mọi phiên, phiên đủ điều kiện hay người dùng hoạt động.
- **Cửa sổ:** chuyển đổi trong cùng phiên, trong 24 giờ, 7 ngày hoặc cả tháng.
- **Attribution:** phân kênh tại lần vào đầu, lần vào cuối hay nguồn gắn cho đơn.
- **Múi giờ và kỳ:** UTC hay giờ Việt Nam, ngày xảy ra sự kiện hay ngày hệ thống nhận sự kiện.
- **Bộ lọc:** loại bot, nội bộ, giao dịch thử nghiệm, hủy đơn và dữ liệu thiếu theo quy tắc nào.
- **Nguồn dữ liệu:** bảng sản phẩm, dữ liệu thanh toán, dữ liệu marketing hoặc bảng trung gian.

Các khác biệt này là **một phần của định nghĩa**, không đơn thuần là lựa chọn trình bày biểu đồ.

## 3. Một mục từ metric dictionary đầy đủ gồm những gì?

Mỗi metric nên có **định danh ổn định** (*metric_id*), **phiên bản định nghĩa** và các trường metadata đủ để người khác tính lại cùng kết quả.

| Nhóm trường | Trường đề xuất | Vai trò |
| --- | --- | --- |
| **Nhận diện** | metric_id, tên hiển thị, mô tả nghiệp vụ, tags, phiên bản | Phân biệt chỉ số với tên gọi tùy biến trên báo cáo |
| **Quy tắc tính** | tử số, mẫu số, phép tổng hợp, đơn vị, quy tắc làm tròn | Bảo đảm tính lại được, nhất là với metric dạng tỷ lệ |
| **Đối tượng và phạm vi** | grain, tập đối tượng đủ điều kiện, loại trừ, dimensions cho phép | Tránh so sánh sai mẫu |
| **Thời gian** | timestamp sự kiện, múi giờ, cửa sổ quy thuộc, độ trễ ghi nhận | Tái lập các kỳ và biết khi nào kết quả “đủ chín” |
| **Nguồn và chất lượng** | nguồn dữ liệu, các phép biến đổi, lineage, kiểm tra đối soát | Phát hiện sai lệch trước khi công bố |
| **Quản trị** | business owner, data steward, người phê duyệt, trạng thái | Có người xử lý khi định nghĩa mâu thuẫn |
| **Phiên bản** | version, ngày bắt đầu/kết thúc hiệu lực, supersedes, changelog | So sánh được trước/sau thay đổi |
| **Phân phối** | dashboard/API/mô hình sử dụng, lịch làm mới, SLA nếu có | Đánh giá tác động khi đổi định nghĩa |
| **Diễn giải** | mục tiêu KPI, giới hạn, các cách dùng sai thường gặp | Không biến một con số thành kết luận quá mức |

Các trường cụ thể có thể khác nhau giữa tổ chức. Tuy nhiên, **tên, công thức, đối tượng, thời gian, nguồn, owner và version** là tối thiểu để metric đủ rõ cho việc đối soát và thay đổi.

### Các quy tắc dễ bị bỏ quên

**Tỷ lệ không tính bằng trung bình tỷ lệ theo nhóm.** Nếu nhóm A có 10 chuyển đổi trên 100 phiên (10%) và B có 9 chuyển đổi trên 900 phiên (1%), tỷ lệ chung là:

\[
\frac{10+9}{100+900}\times100\%=1{,}9\%.
\]

Lấy trung bình \( (10\%+1\%)/2=5{,}5\%\) là sai vì hai nhóm có quy mô khác nhau. Dictionary phải ghi phép gộp là **tổng tử số / tổng mẫu số**, hoặc **trung bình có trọng số phù hợp**, thay vì trung bình số phần trăm đã làm tròn.

**Grain phải rõ.** Một người có thể có nhiều phiên và một phiên có thể tạo nhiều sự kiện đặt thuê. Nếu tử số nói “số phiên có chuyển đổi”, phải đếm **mỗi phiên đúng một lần**, không đếm mọi bản ghi sự kiện.

**Cửa sổ cần kiểm chứng.** Metric “đặt thuê được xác nhận trong 7 ngày sau phiên đầu” đòi hỏi dữ liệu có đủ thời gian theo dõi; phiên quá gần ngày chốt dữ liệu chưa thể đánh giá như phiên cũ.

## 4. Ví dụ: cùng nghiệp vụ, hai phiên bản tỷ lệ chuyển đổi

Giả sử nền tảng đặt thuê theo dõi **tỷ lệ phiên có ít nhất một đặt thuê được xác nhận trong cùng phiên**. Nhóm dữ liệu phát hiện bản đo cũ vẫn giữ phiên bot và phiên kiểm thử nội bộ trong mẫu số.

### 4.1. Định nghĩa cũ — phiên bản 1.0.0

- **metric_id:** `session_booking_conversion_rate`
- **Đơn vị:** phiên truy cập website; mỗi phiên được gán một `session_id` duy nhất.
- **Tử số:** số phiên có ít nhất một đặt thuê xác nhận trong cùng phiên.
- **Mẫu số:** tổng số phiên được ghi nhận, gồm cả bot và phiên kiểm thử nội bộ.
- **Giá trị hiển thị:** phần trăm; gộp theo `SUM(numerator)/SUM(denominator)`.
- **Giới hạn:** phù hợp để tái hiện báo cáo cũ, nhưng mẫu số có các phiên không đại diện cho hành vi người dùng thực.

\[
r_{\text{v1}}=
\frac{\text{Số phiên có đặt thuê xác nhận}}{\text{Tất cả phiên ghi nhận}}\times100\%.
\]

### 4.2. Định nghĩa đề xuất mới — phiên bản 2.0.0

- Giữ **cùng `metric_id`** vì vẫn đo cùng khái niệm kinh doanh, nhưng tăng **major version** do mẫu số thay đổi.
- **Phiên đủ điều kiện:** phiên có `is_bot = false` **và** `is_internal = false`, đã qua kiểm tra trạng thái cờ.
- **Tử số:** số phiên đủ điều kiện có ít nhất một đặt thuê được xác nhận trong cùng phiên.
- **Mẫu số:** tổng số phiên đủ điều kiện.
- **Cửa sổ:** cùng phiên; mỗi phiên chỉ xuất hiện tối đa một lần; ngày được xác định từ thời điểm bắt đầu phiên theo múi giờ `Asia/Ho_Chi_Minh`.
- **Giới hạn:** chỉ phản ánh phiên web có dữ liệu cờ hợp lệ; không phải tỷ lệ theo người dùng hoặc số đơn trên phiên.

\[
r_{\text{v2}}=
\frac{\text{Phiên đủ điều kiện có đặt thuê xác nhận}}
{\text{Tổng phiên đủ điều kiện}}\times100\%.
\]

Không được mặc định `null` trong `is_bot` hay `is_internal` là `false`. Nếu cờ thiếu, phải đánh giá chất lượng và quy tắc xử lý trước khi áp dụng định nghĩa mới.

### 4.3. Dữ liệu song song để đối soát thay đổi

**Số liệu sau đều giả định.** Mỗi bản ghi tổng hợp tương ứng một giai đoạn 14 ngày; chỉ số đã được tính từ các phiên có khóa duy nhất. Trong ví dụ, mọi phiên có đặt thuê xác nhận đều thuộc tập đủ điều kiện.

| Giai đoạn theo ngày bắt đầu phiên | Tất cả phiên | Phiên bot/nội bộ loại trừ | Phiên đủ điều kiện | Phiên đủ điều kiện có đặt thuê xác nhận |
| --- | ---: | ---: | ---: | ---: |
| 01–14/10/2026 | 10.000 | 1.000 | 9.000 | 450 |
| 15–28/10/2026 | 12.000 | 2.000 | 10.000 | 500 |

Tính **cả hai phiên bản trên cùng dữ liệu**:

| Giai đoạn | Theo v1.0.0 | Theo v2.0.0 |
| --- | ---: | ---: |
| 01–14/10 | \(450/10\,000=4{,}50\%\) | \(450/9\,000=5{,}00\%\) |
| 15–28/10 | \(500/12\,000\approx4{,}17\%\) | \(500/10\,000=5{,}00\%\) |
| **Xu hướng giữa hai giai đoạn** | **Giảm khoảng 0,33 điểm phần trăm** | **Không đổi** |

Số liệu minh họa cho thấy **chênh lệch kết quả chỉ do thay đổi định nghĩa mẫu số**. Với v1, tỷ lệ đi xuống vì tỷ trọng phiên bị loại trừ tăng; với v2, tỷ lệ trong tập đủ điều kiện giữ nguyên. Không thể kết luận chất lượng sản phẩm hay hiệu quả marketing cải thiện chỉ vì số v2 lớn hơn số v1.

**Chú ý về thời điểm hiệu lực:** nếu v2 chỉ có hiệu lực chính thức từ **01/11/2026**, bảng v2 tính trên dữ liệu tháng 10 là **chạy song song/đối soát hồi tố** (*shadow calculation*), không tự động trở thành số KPI chính thức của tháng 10. Nếu tổ chức quyết định công bố lại chuỗi lịch sử theo v2, phải ghi đó là **chuỗi đã tái lập (restated)** cùng ngày công bố và nguồn tính; giữ khả năng truy lại kết quả v1 ban đầu.

## 5. Biểu diễn từ điển và phiên bản một cách có thể kiểm tra

Một bản ghi định nghĩa ở dạng YAML hoặc một hàng trong registry có thể như sau. **Đây là ví dụ minh họa trong bài học, không phải yêu cầu tạo file ngoài bài.**

~~~yaml
metric_id: session_booking_conversion_rate
version: 2.0.0
display_name: "Tỷ lệ phiên web có đặt thuê xác nhận"
description: "Tỷ lệ phiên đủ điều kiện có ít nhất một đặt thuê được xác nhận trong cùng phiên."
status: approved
supersedes: "1.0.0"
effective_from: "2026-11-01T00:00:00+07:00"
effective_to: null
business_owner: "Product Analytics Lead"  # Vai trò minh họa
data_steward: "Analytics Engineer"         # Vai trò minh họa

grain: "1 row / unique session_id"
time_field: session_started_at
timezone: "Asia/Ho_Chi_Minh"
population: "is_bot = false AND is_internal = false"
numerator: "eligible sessions with confirmed_booking_in_session = true"
denominator: "all eligible sessions"
unit: percent
aggregation: "SUM(numerator) / SUM(denominator) * 100"
rounding: "2 decimals for display; keep full precision for calculations"
allowed_dimensions: ["local_date", "channel", "device"]
source_model: "analytics.session_facts"
refresh_frequency: daily

quality_checks:
  - "session_id must be unique and not null"
  - "is_bot and is_internal must not be null in published population"
  - "0 <= numerator <= denominator"
  - "aggregated sessions reconcile with the approved source"
change_reason: "Exclude verified bot and internal sessions consistently."
approval_record: "RFC-METRIC-042"          # Mã minh họa, chưa phải phê duyệt thật
~~~

Phân biệt rõ:

- **`metric_id`:** định danh ổn định cho khái niệm cần đo; không dùng nhãn dịch/chữ viết tắt làm khóa duy nhất.
- **`version`:** định danh **bất biến** của định nghĩa; bản đã được công bố không được chỉnh nội dung tính toán âm thầm.
- **`effective_from` / `effective_to`:** thời điểm định nghĩa được áp dụng theo **quy tắc xuất bản chính thức**, ví dụ khoảng nửa mở `[effective_from, effective_to)`. Đặt ranh giới này tường minh để không chồng lấn.
- **`status`:** trạng thái vòng đời bản định nghĩa, không đồng nhất với ngày hiệu lực.
- **`approval_record`:** liên kết quyết định của người chịu trách nhiệm; dùng thông tin có thật trong dự án, không tự suy từ tên người tạo commit.
- **`source_model`, `allowed_dimensions`:** đủ chi tiết để xác định các phép tính được phép phân đoạn và đối soát, không coi đây là mô hình thực thi hoàn chỉnh.

Với hệ thống có dữ liệu trễ hoặc tái xử lý, chỉ lưu *ngày hiệu lực* là chưa đủ. Nên theo dõi thêm **thời điểm phê duyệt/công bố**, **ngày dữ liệu được chốt**, **thời điểm tính** và **phiên bản snapshot hoặc mã chạy**. Nhờ đó có thể trả lời: *“Tại thời điểm gửi báo cáo, dashboard hiển thị số nào, dựa trên định nghĩa và tập dữ liệu nào?”*

## 6. Thiết kế chính sách phiên bản

Có thể dùng quy ước kiểu **major.minor.patch**; đây là **chính sách nội bộ đề xuất**, không phải quy tắc bắt buộc của mọi công cụ BI.

| Loại | Ví dụ thay đổi | Mức xử lý đề xuất |
| --- | --- | --- |
| **Major (2.0.0)** | Đổi tử số/mẫu số, grain, cách quy thuộc thời gian, tiêu chí đủ điều kiện hoặc phép gộp | Tạo bản định nghĩa mới; đánh giá khả năng so sánh chuỗi; bắt buộc review và kế hoạch chuyển đổi |
| **Minor (2.1.0)** | Thêm chiều phân đoạn được hỗ trợ hoặc metadata cho mục đích mới mà cách tính chính **không đổi** | Kiểm tra tương thích với người dùng cũ và quyền dữ liệu; thông báo khi ảnh hưởng đầu ra |
| **Patch (2.1.1)** | Sửa lỗi chính tả, ví dụ minh họa hoặc cách trình bày **không làm thay đổi số được tính** | Ghi changelog và kiểm tra tài liệu |

**Sửa bug làm thay đổi số liệu thực tế** là trường hợp quan trọng: dù nhóm kỹ thuật muốn đặt nhãn “patch”, vẫn phải áp dụng mức quản trị như một **thay đổi có tác động tới kết quả**: tính lại, đối soát, thông báo người dùng, ghi bản nào xuất hiện trong báo cáo cũ. Không được lấy nhãn phiên bản nhẹ để bỏ qua kiểm soát.

Nếu thay đổi làm metric chuyển sang đo một khái niệm hoàn toàn khác — ví dụ từ “tỷ lệ phiên đặt thuê xác nhận” sang “số đơn hoàn tất thuê trên người dùng” — nên cân nhắc **tạo `metric_id` mới**, thay vì giữ cùng định danh rồi tăng major.

### Trạng thái vòng đời đề xuất

~~~text
draft -> proposed -> approved -> active -> deprecated -> retired
                  \-> rejected
~~~

- **Draft / proposed:** đang soạn và lấy ý kiến; chưa dùng làm KPI chính thức.
- **Approved:** định nghĩa đã được thông qua nhưng chưa đến ngày hiệu lực.
- **Active:** phiên bản được dùng cho các kết quả mới theo chính sách đã công bố.
- **Deprecated:** có phiên bản thay thế; vẫn được truy vấn để chuyển đổi và kiểm toán.
- **Retired:** không còn cung cấp cho các tác vụ vận hành mới, nhưng giữ metadata và kết quả/snapshot cần thiết theo chính sách lưu trữ.

Không nhất thiết chỉ một version xuất hiện trong kho: có thể đồng thời duy trì **v1 để tái lập báo cáo cũ**, **v2 cho báo cáo mới** và một **bản đề xuất v3** đang kiểm tra. Tuy nhiên, mỗi dashboard hoặc API phải thể hiện **phiên bản nào đang được dùng**.

## 7. Quy trình thay đổi định nghĩa có kiểm soát

Một thay đổi metric nên đi qua các bước sau, có đầu ra và người chịu trách nhiệm cụ thể.

### Bước 1 — Tạo yêu cầu thay đổi (*change request*)

Người đề xuất ghi:

- Metric ID và phiên bản hiện tại.
- Lý do: sai đo lường, đổi chính sách, nhu cầu nghiệp vụ mới hay sửa chất lượng dữ liệu.
- Định nghĩa trước/sau ở mức **tử số, mẫu số, grain, cửa sổ, attribution, chiều phân đoạn**.
- Dự kiến ảnh hưởng đến số KPI, mục tiêu, incentive, báo cáo đối ngoại hoặc sản phẩm.
- Ngày dự kiến hiệu lực và ai quyết định.

Yêu cầu “tăng tỷ lệ bằng cách loại thêm phiên” cần bị kiểm tra kỹ: **metric phải phản ánh đúng khái niệm kinh doanh**, không đổi định nghĩa để làm KPI trông đẹp hơn.

### Bước 2 — Đánh giá phụ thuộc và khả năng tương thích

Tìm nơi dùng chỉ số: dashboard điều hành, bảng BI, truy vấn SQL định kỳ, báo cáo marketing, mô hình dự báo, logic cảnh báo, phân tích A/B và tài liệu mục tiêu. Ghi mỗi nơi đang tham chiếu metric theo **ID hay chỉ theo tên**, version cố định hay tự lấy version mới nhất.

Phân loại tác động:

1. **Chỉ mô tả:** đổi nhãn/metadata, không đổi số.
2. **Thay đổi tập dữ liệu hoặc số tính:** chênh lệch baseline, xu hướng, các ngưỡng cảnh báo hoặc mục tiêu.
3. **Thay đổi hành vi sử dụng:** cảnh báo phát sớm/muộn, báo cáo không so sánh trực tiếp, mô hình đánh giá trên nhãn khác.
4. **Thay đổi lịch sử:** có cần *restatement* hay phải giữ nguyên báo cáo đã khóa sổ?

Lưu *impact list* với chủ sở hữu từng dashboard/báo cáo. Không chỉ thông báo nhóm phân tích rồi mặc định tất cả nơi dùng tự cập nhật đúng.

### Bước 3 — Viết đặc tả mới và chạy song song

Triển khai bản mới **bên cạnh** bản cũ trên cùng tập phiên được xác nhận. Đối soát:

- Chất lượng đầu vào: trùng `session_id`, cờ bot/nội bộ thiếu, phiên không ghép được với xác nhận đặt.
- Tính đúng tử số và mẫu số theo **từng phiên bản**.
- Sai lệch tổng và sai lệch theo ngày, kênh, thiết bị; mức độ phù hợp với thay đổi định nghĩa.
- Tính ổn định lịch sử và tác động của bản ghi đến muộn, loại trừ, backfill.
- Sự khác nhau giữa **biến động hoạt động thật** và **chênh do định nghĩa**.

**Không đặt tiêu chí “v1 bằng v2”** nếu thay đổi định nghĩa có chủ đích khiến số khác nhau. Thay vào đó, phải chứng minh **chênh lệch có thể giải thích** bằng số phiên bị loại hoặc quy tắc tính mới.

### Bước 4 — Phê duyệt theo vai trò

Có thể phân chia trách nhiệm:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business owner / KPI owner** | Xác nhận chỉ số phản ánh mục tiêu kinh doanh, quyết định thời điểm và cách truyền thông |
| **Data steward / analytics engineer** | Xác nhận đặc tả nguồn, logic tính, chất lượng và khả năng tái lập |
| **Data analyst / data scientist** | Lượng hóa chênh lệch, diễn giải tác động tới phân tích, thí nghiệm hoặc dự báo |
| **Người sở hữu dashboard/API** | Xác nhận kế hoạch chuyển đổi, kiểm tra ngưỡng cảnh báo và nơi tham chiếu |
| **Người phê duyệt được phân quyền** | Chốt phiên bản hiệu lực, chính sách backfill và lưu vết quyết định |

Một người có thể đảm nhận nhiều vai trò ở nhóm nhỏ; trách nhiệm và bằng chứng phê duyệt vẫn cần được ghi rõ.

### Bước 5 — Xuất bản và chuyển đổi người sử dụng

- Cấp **version mới** và ngày hiệu lực; khóa nội dung định nghĩa đã xuất bản.
- Công bố **tóm tắt thay đổi và bảng đối chiếu** trước/sau cho cùng khoảng dữ liệu.
- Gắn version vào dashboard, export, API hoặc dataset được công bố.
- Chuyển từng nơi dùng có kiểm tra; cập nhật baseline, mục tiêu và ngưỡng cảnh báo khi được duyệt.
- Theo dõi sự cố đo lường, sai lệch bất thường và phản hồi sau khi chuyển.
- Đặt lịch ngừng sử dụng phiên bản cũ nhưng giữ đường truy vết theo chính sách.

Khi dashboard hiển thị đường thời gian dài qua mốc thay đổi, nên **tái lập toàn bộ đường theo một version** nếu dữ liệu cho phép, hoặc **đánh dấu điểm đứt gãy rõ ràng** và ghi rằng các giai đoạn không so sánh trực tiếp. Không nối một đoạn v1 với một đoạn v2 rồi mô tả đường mới là “tăng trưởng”.

## 8. Thời gian hiệu lực, dữ liệu đến muộn và tái lập báo cáo

Cần phân biệt tối thiểu bốn trục thời gian:

1. **Event time:** khi phiên/đơn/sự kiện thực sự phát sinh.
2. **Ingestion / processing time:** khi sự kiện được nhận và xử lý; có thể trễ hơn event time.
3. **Definition effective time:** khi phiên bản metric được quy định áp dụng cho kết quả chính thức.
4. **Publication / as-of time:** khi kết quả được tính hoặc công bố cho người đọc.

Ví dụ: phiên bắt đầu lúc 23:58 ngày 31/10 theo giờ Việt Nam, đặt thuê xác nhận lúc 00:04 ngày 01/11 và được đồng bộ lúc 02:00 ngày 01/11. Nếu quy tắc là **“cùng phiên, quy ngày theo lúc bắt đầu phiên”**, kết quả thuộc cohort ngày **31/10**. Nếu quy ngày theo thời gian đặt thuê, nó thuộc **01/11**. Hai cách đều có thể hữu ích cho mục tiêu khác nhau; dictionary phải chọn rõ một cách.

### Chính sách lịch sử cần quyết định trước

| Phương án | Cách công bố | Phù hợp khi |
| --- | --- | --- |
| **Giữ số đã công bố** (*as originally reported*) | Kỳ cũ giữ v1, kỳ mới dùng v2; gắn nhãn điểm đổi | Báo cáo đã khóa sổ, cần tái lập quyết định lịch sử |
| **Tái lập chuỗi lịch sử** (*restated on v2*) | Tính lại kỳ cũ bằng v2, xuất thành chuỗi riêng có nhãn và thời điểm công bố | Có dữ liệu lịch sử đạt chuẩn, cần so sánh nhất quán |
| **Cùng xuất bản hai chuỗi** | V1 phục vụ kiểm toán, v2 phục vụ so sánh mới; hiển thị rõ tên/version | Giai đoạn chuyển đổi, cần giải thích chênh lệch |

Nếu sự kiện đến muộn làm thay đổi tỷ lệ sau ngày công bố, phải có **chính sách chốt dữ liệu** và **phiên bản kết quả**. Ngay cả khi định nghĩa vẫn là v2, kết quả tính ngày 03/11 có thể khác kết quả tính ngày 05/11 vì một đơn được đồng bộ muộn. **Version định nghĩa và version/snapshot dữ liệu là hai khái niệm riêng.**

Bản ghi kết quả KPI nên giữ các trường tối thiểu như:

~~~text
metric_id
definition_version
period_start / period_end
timezone
filters_and_dimensions
numerator / denominator
value_unrounded / display_value
source_snapshot_id hoặc data_as_of
calculated_at / published_at
quality_status
~~~

Nhờ vậy việc đối soát không phụ thuộc vào ảnh chụp dashboard hoặc trí nhớ người phân tích.

## 9. Thực hành bằng Python: kiểm tra hai phiên bản và tác động

Sử dụng Python/pandas để tính từ bảng tổng hợp giả định; với dữ liệu vận hành thật, bước xác nhận **mỗi phiên duy nhất** và phân loại bot/nội bộ phải được làm ở mức sự kiện hoặc bảng phiên chuẩn hóa trước khi tổng hợp.

~~~python
import pandas as pd

# Dữ liệu minh họa đã đối soát: phiên chuyển đổi đều nằm trong tập đủ điều kiện.
data = pd.DataFrame([
    {
        "period": "2026-10-01_to_2026-10-14",
        "all_sessions": 10_000,
        "excluded_sessions": 1_000,
        "confirmed_sessions": 450,
    },
    {
        "period": "2026-10-15_to_2026-10-28",
        "all_sessions": 12_000,
        "excluded_sessions": 2_000,
        "confirmed_sessions": 500,
    },
])

data["eligible_sessions"] = data["all_sessions"] - data["excluded_sessions"]

# Các kiểm tra số học cần thiết nhưng chưa thay thế đánh giá chất lượng nguồn.
assert (data["eligible_sessions"] > 0).all()
assert (data["confirmed_sessions"] >= 0).all()
assert (data["confirmed_sessions"] <= data["eligible_sessions"]).all()

data["v1_pct"] = 100 * data["confirmed_sessions"] / data["all_sessions"]
data["v2_pct"] = 100 * data["confirmed_sessions"] / data["eligible_sessions"]
data["definition_gap_pp"] = data["v2_pct"] - data["v1_pct"]

print(data[[
    "period", "all_sessions", "eligible_sessions",
    "confirmed_sessions", "v1_pct", "v2_pct",
    "definition_gap_pp"
]].round(2).to_string(index=False))

# So sánh xu hướng CHỈ giữa các giá trị tính theo cùng định nghĩa.
trend_v1_pp = data.loc[1, "v1_pct"] - data.loc[0, "v1_pct"]
trend_v2_pp = data.loc[1, "v2_pct"] - data.loc[0, "v2_pct"]

assert round(data.loc[0, "v1_pct"], 2) == 4.50
assert round(data.loc[1, "v1_pct"], 2) == 4.17
assert (data["v2_pct"] == 5.0).all()

print(f"Xu huong v1: {trend_v1_pp:.2f} diem phan tram")  # -0.33
print(f"Xu huong v2: {trend_v2_pp:.2f} diem phan tram")  #  0.00
~~~

Kết quả mong đợi: v1 là **4,50% → khoảng 4,17%**; v2 là **5,00% → 5,00%**. Sự khác biệt đến từ việc loại trừ lần lượt 1.000 và 2.000 phiên ở mẫu số, **không chứng minh thay đổi kinh doanh**.

Khi tính từ dữ liệu từng phiên, cần đặt kiểm tra **định danh không trùng**, **cờ loại trừ không thiếu**, **tử số là tập con của mẫu số**, **quy tắc xác nhận trong cùng phiên**, rồi tính lại cả hai metric trên cùng snapshot. Không gán lại version theo tên cột tùy ý mà không đối chiếu đặc tả đã được phê duyệt.

### Gợi ý SQL minh họa ở mức phiên

Giả sử `analytics.session_facts` có **một hàng mỗi `session_id`**, `session_date_local` đã được tính đúng múi giờ, hai cờ không null và `has_confirmed_booking` phản ánh kết quả trong cùng phiên. Đoạn dưới theo cú pháp SQL phổ biến ở các hệ quản trị có hỗ trợ `DATE 'YYYY-MM-DD'`, có thể cần chỉnh theo hệ thống cụ thể:

~~~sql
WITH labeled_sessions AS (
    SELECT
        CASE
            WHEN session_date_local < DATE '2026-10-15' THEN '01-14/10'
            ELSE '15-28/10'
        END AS period,
        CASE
            WHEN is_bot = FALSE AND is_internal = FALSE THEN 1
            ELSE 0
        END AS is_eligible,
        CASE WHEN has_confirmed_booking = TRUE THEN 1 ELSE 0 END AS converted
    FROM analytics.session_facts
    WHERE session_date_local >= DATE '2026-10-01'
      AND session_date_local < DATE '2026-10-29'
)
SELECT
    period,
    COUNT(*) AS all_sessions,
    SUM(is_eligible) AS eligible_sessions,
    SUM(converted) AS confirmed_sessions_v1,
    SUM(is_eligible * converted) AS confirmed_sessions_v2,
    100.0 * SUM(converted)
        / NULLIF(COUNT(*), 0) AS conversion_v1_pct,
    100.0 * SUM(is_eligible * converted)
        / NULLIF(SUM(is_eligible), 0) AS conversion_v2_pct
FROM labeled_sessions
GROUP BY period
ORDER BY period;
~~~

Nếu bảng có nhiều dòng cho cùng phiên hoặc cờ bot nội bộ bị null, **phải sửa/chuẩn hóa dữ liệu đầu vào** trước khi dùng phép tính này. Chỉ đổi `COUNT(*)` thành `COUNT(DISTINCT session_id)` mà vẫn cộng tử số trên nhiều dòng sẽ không bảo đảm đúng.

## 10. Dùng metric có phiên bản trong EDA, thử nghiệm và dự báo

**EDA và phân khúc:** cùng metric và cùng version phải được áp dụng cho mọi phân khúc; các nhóm so sánh phải có mẫu số tương ứng và cùng quy tắc loại trừ. Ghi chi tiết mỗi bộ lọc và xử lý dữ liệu thiếu. Khi gộp nhóm, tính lại từ tổng tử số/mẫu số.

**Kiểm định giả thuyết:** định nghĩa metric phải được chốt **trước khi nhìn kết quả** để tránh thay đổi tiêu chí theo hướng có lợi. Nếu đổi metric sau khi kiểm tra dữ liệu, công bố đó là phân tích bổ sung hoặc thăm dò; cân nhắc kiểm định nhiều lần và độ bất định thích hợp.

**A/B testing:** phiên bản metric phải xác định trước thí nghiệm, nhất quán giữa các nhóm. Nếu định nghĩa thay đổi giữa kỳ thử, cần đánh giá lại kế hoạch phân tích, tránh trộn số; nếu cần báo cáo lại, trình bày rõ phân tích gốc và phân tích tái lập theo version mới. Khi đơn vị phân bổ là người dùng nhưng chỉ số tính trên phiên, phải tính đến phụ thuộc nhiều phiên của cùng người trong suy luận thống kê.

**Dự báo:** nhãn mục tiêu và đặc trưng phải dùng định nghĩa có thể tái lập. Một đứt gãy KPI do đổi mẫu số có thể khiến mô hình tưởng xuất hiện “xu hướng” mới. Nên tái lập chuỗi bằng cùng version nếu đủ dữ liệu, hoặc mô hình hóa/ghi nhận điểm thay đổi với hạn chế rõ ràng; tuyệt đối không đưa biến tương lai vào đặc trưng huấn luyện.

**Ra quyết định:** ngưỡng KPI, cảnh báo, incentive hoặc mục tiêu kinh doanh vốn dùng v1 không tự động phù hợp với v2. Cần lập lại baseline và ngưỡng dựa trên ý nghĩa kinh doanh, không chỉ cộng cố định chênh lệch đo trên một tháng.

## 11. Quy tắc chất lượng và giám sát sau khi xuất bản

Kế hoạch kiểm soát nên có kiểm tra ở **ba lớp**:

| Lớp | Ví dụ kiểm tra | Phản ứng khi không đạt |
| --- | --- | --- |
| **Nguồn dữ liệu** | Tính duy nhất `session_id`, timestamp hợp lệ, các cờ loại trừ không null, số đơn được xác nhận đối soát được | Cảnh báo chủ dữ liệu, cô lập kỳ bị lỗi hoặc hoãn công bố |
| **Logic metric** | \(0\leq numerator\leq denominator\), mẫu số dương, tổng theo nhóm bằng tổng toàn bộ theo cùng phạm vi, đúng version | Kiểm tra phép join/bộ lọc/đơn vị, không xuất bản số sai |
| **Nơi sử dụng** | Dashboard/API thể hiện version, ngưỡng đúng version, lineage đầy đủ, không trộn chuỗi không tương thích | Chặn hoặc sửa bản xuất, thông báo người sử dụng và lưu lịch sử điều chỉnh |

Có thể chọn ngưỡng cảnh báo phù hợp: ví dụ **ít nhất 99,5%** phiên có cờ phân loại hợp lệ và sai lệch tổng phiên so với nguồn đối soát **không quá 0,5%**. Đây chỉ là **ngưỡng minh họa**; phải được thống nhất trước khi đo và không thay thế việc xem các nhóm có tỷ lệ thiếu cao.

Ngoài kiểm tra đúng công thức, cần giám sát **độ trễ dữ liệu, tỷ trọng phiên bị loại, chênh lệch v2–v1 và thay đổi theo phân khúc**. Nếu tỷ trọng bot tăng đột biến, metric v2 có thể vẫn ổn, nhưng bộ phận vận hành vẫn cần biết sự kiện này vì nó liên quan đến chất lượng lưu lượng và tracking.

### Các sai lầm thường gặp

1. **Sửa SQL trực tiếp trên dashboard** mà không cập nhật dictionary, owner và version.
2. **Thay đổi lịch sử im lặng**, khiến không thể tái hiện báo cáo đã gửi.
3. **Dùng nhãn hiển thị làm định danh**, khiến hai logic khác nhau có cùng tên.
4. **Tính trung bình tỷ lệ theo phân khúc** mà bỏ qua trọng số mẫu số.
5. **Không quản trị múi giờ/cửa sổ/độ trễ**, khiến cùng dữ liệu cho hai kết quả khác nhau.
6. **Đổi KPI trong lúc thí nghiệm** mà không ghi phiên bản và tác động tới suy luận.
7. **Duyệt định nghĩa mà không kiểm tra người dùng phụ thuộc**, khiến dashboard mới và báo cáo cũ mâu thuẫn.
8. **Xem major/minor/patch như bảo đảm chất lượng** thay vì đánh giá tác động thực tế tới kết quả.

## 12. Mẫu yêu cầu thay đổi định nghĩa metric

Khi đề xuất thay đổi trong dự án thật, có thể dùng biểu mẫu ngắn sau:

~~~text
METRIC ID:
TÊN HIỂN THỊ / MỤC ĐÍCH KINH DOANH:
VERSION HIỆN TẠI -> VERSION ĐỀ XUẤT:
TRẠNG THÁI HIỆN TẠI, NGÀY HIỆU LỰC ĐỀ XUẤT:
BUSINESS OWNER / DATA STEWARD / NGƯỜI PHÊ DUYỆT:

ĐỊNH NGHĨA CŨ:
  Grain, đối tượng, tử số, mẫu số, thời gian, filters, đơn vị

ĐỊNH NGHĨA MỚI:
  Grain, đối tượng, tử số, mẫu số, thời gian, filters, đơn vị

LÝ DO THAY ĐỔI:
DỮ LIỆU / LOGIC TÍNH / VERSION MÃ NGUỒN:
DANH SÁCH DASHBOARD, API, BÁO CÁO, THÍ NGHIỆM BỊ ẢNH HƯỞNG:
SO SÁNH SONG SONG CÙNG SNAPSHOT:
  Tử số, mẫu số, kết quả, chênh lệch tổng và theo phân khúc

NGÀY CHỐT DỮ LIỆU, QUY TẮC LATE-ARRIVAL / BACKFILL:
CHÍNH SÁCH LỊCH SỬ: GIỮ NGUYÊN / RESTATED / XUẤT CẢ HAI
CÁCH TRUYỀN THÔNG VÀ CHUYỂN DASHBOARD:
CHỈ SỐ CHẤT LƯỢNG VÀ TIÊU CHÍ PHÊ DUYỆT:
PHÊ DUYỆT, NGÀY CÔNG BỐ, NGƯỜI CHỊU TRÁCH NHIỆM:
KẾ HOẠCH ROLLBACK / NGỪNG VERSION CŨ:
~~~

Trường “rollback” ở đây nghĩa là **khôi phục cách phân phối/kết quả đã được duyệt** khi bản phát hành gặp lỗi; không xóa lịch sử phiên bản mới đã xuất bản. Mọi đính chính số liệu cũng cần lưu vết.

## 13. Tự kiểm tra

**Câu 1.** Một dashboard tính tỷ lệ chuyển đổi bằng số đơn đã xác nhận chia số phiên; dashboard khác tính số người dùng có đặt chia tổng số người dùng. Có được coi đây là hai cách hiển thị của một metric không? Cần làm gì trong dictionary?

**Câu 2.** Với dữ liệu ví dụ, hãy tính tỷ lệ v1 và v2 cho giai đoạn 15–28/10/2026. Nếu dashboard ngày hôm qua dùng v1, hôm nay chuyển sang v2, có được nói KPI tăng từ khoảng 4,17% lên 5,00% nhờ cải thiện sản phẩm không?

**Câu 3.** Người quản lý đề nghị thêm bộ lọc loại bot, nhưng không muốn tạo version mới vì tên KPI giữ nguyên. Hãy nêu ít nhất ba rủi ro nếu chấp nhận thay đổi âm thầm.

**Câu 4.** Một mô hình dự báo dùng lịch sử KPI v1 đến 31/10 và KPI v2 từ 01/11 làm cùng một cột mục tiêu. Vấn đề là gì? Có thể xử lý thế nào?

**Câu 5.** Số liệu tháng 10 đã công bố ngày 02/11 được tính lại ngày 05/11 vì sự kiện đến muộn. Metric vẫn là v1.0.0. Thông tin gì phải lưu để có thể tái hiện cả hai lần công bố?

### Gợi ý tự đối chiếu

- **Câu 1:** **Không.** Khác grain và mẫu số; phải xác định rõ hai metric hoặc hai định nghĩa có phân biệt ID/phiên bản, mỗi cái có tên và công thức không nhập nhằng.
- **Câu 2:** v1 \(500/12\,000\approx4{,}17\%\); v2 \(500/10\,000=5{,}00\%\). **Không**, vì chênh lệch là do định nghĩa, không phải biến động hành vi thật.
- **Câu 3:** Đứt gãy so sánh lịch sử; ngưỡng cảnh báo/mục tiêu sai; người dùng khác tính khác; không tái lập báo cáo cũ; mô hình/thí nghiệm dùng nhãn không nhất quán.
- **Câu 4:** Chuỗi có đứt gãy do thay đổi định nghĩa, gây sai đánh giá xu hướng/dự báo. Cần tái lập bằng cùng version khi dữ liệu cho phép, hoặc ghi điểm thay đổi và mô hình hóa/giới hạn phân tích một cách công khai.
- **Câu 5:** `metric_id`, `definition_version`, khoảng kỳ, dữ liệu/snapshot `as_of`, thời điểm tính/công bố, tử số/mẫu số, bộ lọc, mã logic và lịch sử đính chính.

## Ghi nhớ

- **Một tên chỉ số không đủ để xác định cách tính.** Dictionary phải gắn định nghĩa với đối tượng, thời gian, nguồn, phiên bản và trách nhiệm.
- **Thay đổi công thức hoặc tập mẫu có thể làm thay đổi số KPI mà hoạt động kinh doanh không đổi.** So sánh xu hướng phải sử dụng một định nghĩa nhất quán.
- **Phiên bản định nghĩa và phiên bản dữ liệu khác nhau.** Cả hai đều cần lưu nếu muốn tái lập báo cáo.
- **Mọi thay đổi ảnh hưởng đến kết quả cần đối soát, phê duyệt và truyền thông.** Đổi nhãn version không thay thế đánh giá tác động.
- **Metric có quản trị tốt phục vụ phân tích đáng tin:** từ EDA, kiểm định, phân khúc, thử nghiệm đến dự báo và khuyến nghị hành động.

Một metric dictionary hữu ích không chỉ cho biết “con số hiện tại là bao nhiêu”, mà còn trả lời **“con số ấy có nghĩa gì, ai chịu trách nhiệm, tại thời điểm nào nó được tính theo quy tắc nào, và ta có thể so sánh nó với số nào”**.
