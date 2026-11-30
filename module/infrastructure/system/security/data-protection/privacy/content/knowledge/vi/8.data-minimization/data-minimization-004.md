# Giảm độ chi tiết của dữ liệu

> **Chương:** Tối thiểu hóa dữ liệu  
> **Phạm vi:** Giảm mức chi tiết của dữ liệu cá nhân ngay từ khâu thu thập hoặc khi tạo bản sao, truyền giữa dịch vụ, lưu trữ, phân tích và chia sẻ. Nội dung kết hợp Privacy by Design, quản lý mục đích, minh bạch, quyền của chủ thể dữ liệu, giới hạn lưu giữ và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giảm độ chi tiết (granularity reduction)** với bỏ hẳn trường dữ liệu, giả danh hóa, tổng hợp và ẩn danh hóa.
2. Xác định mức chi tiết **thực sự cần thiết** theo mục đích: thời gian, vị trí, tuổi, độ chính xác số, nội dung văn bản, sự kiện hành vi và định danh.
3. Lựa chọn cách **làm tròn, chia khoảng, gom nhóm, giới hạn độ phân giải, cắt bỏ chi tiết, rút ngắn tần suất lấy mẫu hoặc thay bằng thống kê** phù hợp với yêu cầu nghiệp vụ.
4. Nhận diện rủi ro **tái nhận diện, nhóm quá nhỏ, phép trừ giữa nhiều truy vấn, nguồn dữ liệu liên kết và các bản sao vẫn giữ độ chi tiết gốc**.
5. Thiết kế pipeline, API, schema sự kiện, dashboard và cơ chế kiểm thử để dữ liệu có độ chi tiết phù hợp được bảo vệ trong toàn bộ vòng đời.
6. Đánh giá lợi ích, giới hạn và tác động đến tính chính xác, khả năng gỡ lỗi, thực hiện quyền dữ liệu, lưu giữ và chia sẻ.

## 1. Độ chi tiết của dữ liệu là gì?

**Độ chi tiết của dữ liệu (data granularity)** mô tả mức phân giải mà một giá trị hoặc tập dữ liệu biểu diễn. Cùng một thông tin có thể được ghi ở nhiều mức:

- **Thời gian:** thời điểm chính xác đến mili giây → phút → giờ → ngày → tháng.
- **Vị trí:** tọa độ GPS chính xác → ô lưới địa lý → quận/huyện → tỉnh/thành → quốc gia.
- **Độ tuổi:** ngày sinh → tuổi theo năm → nhóm tuổi năm năm hoặc mười năm → nhóm rộng hơn.
- **Số đo:** số có nhiều chữ số thập phân → giá trị làm tròn → khoảng giá trị → nhãn mức độ.
- **Hành vi:** từng cú nhấp → số lượt theo phiên → số lượt theo ngày → xu hướng theo tuần.
- **Nội dung:** văn bản nhập tự do → nhãn chủ đề → phân loại rộng → số lượng theo nhóm.
- **Định danh:** bản ghi gắn ID cá nhân → kết quả theo nhóm → chỉ số không còn cần ID trong báo cáo.

Ví dụ, một tính năng thống kê người học hoạt động theo tháng có thể cần biết **tháng có hoạt động**, nhưng không cần biết **giây người đó mở mỗi bài học**. Nếu dashboard chỉ cần tổng số, việc sao chép timestamp mili giây và mã người học sang mọi lớp BI tạo thêm chi tiết mà mục đích hiển thị không cần.

**Giảm độ chi tiết** là chủ động hạ mức phân giải để đáp ứng mục đích với ít thông tin riêng tư hơn. Đây là **một cách thực hiện nguyên tắc tối thiểu hóa dữ liệu**: chỉ xử lý dữ liệu phù hợp, liên quan và cần thiết cho mục đích xác định.

Tuy nhiên, giảm độ chi tiết **không tự động** đồng nghĩa với đã ẩn danh hóa. Một ngày đăng nhập không có giờ vẫn có thể là dữ liệu cá nhân nếu gắn với `learner_id`. Một báo cáo chỉ chứa số lượng vẫn có thể tiết lộ hành vi của một người nếu nhóm quan sát quá nhỏ.

## 2. Giảm độ chi tiết khác gì với các kỹ thuật lân cận?

| Kỹ thuật | Ví dụ | Hiệu quả chính | Điều chưa được bảo đảm |
| --- | --- | --- | --- |
| **Không thu thập** | Không hỏi GPS nếu tính năng chỉ cần chọn ngôn ngữ | Loại bỏ hẳn nguồn rủi ro từ trường dữ liệu không cần | Những trường còn thu thập vẫn phải được quản lý. |
| **Giảm độ chi tiết** | Chỉ lưu tháng thay vì ngày giờ sự kiện | Giảm độ chính xác và khả năng suy luận từng hoạt động | Một bản ghi gắn ID vẫn có thể xác định cá nhân. |
| **Làm tròn / lượng tử hóa** | 23,74 phút → khoảng 20–30 phút | Giới hạn độ chính xác của một số đo | Ranh giới khoảng và nhiều lần đo có thể làm lộ thêm thông tin. |
| **Gom nhóm / tổng hợp** | 1.000 lượt sự kiện → số người hoạt động theo tháng | Giảm số bản ghi và chi tiết trong kết quả | Nhóm nhỏ, truy vấn lặp hoặc liên kết nguồn khác vẫn nguy hiểm. |
| **Giả danh hóa** | Thay email bằng mã tham chiếu có bảng ánh xạ riêng | Giảm sự xuất hiện của định danh trực tiếp | Mã tham chiếu vẫn có thể liên kết tới người thật. |
| **Ẩn danh hóa** | Xử lý để không còn khả năng nhận diện bằng phương tiện có thể được sử dụng hợp lý trong bối cảnh | Có thể loại khả năng xác định cá nhân khi đạt yêu cầu thực tế | Cần đánh giá tái nhận diện; đổi tên trường hoặc tổng hợp một lần chưa đủ. |
| **Giới hạn tần suất** | Chỉ lấy mẫu mỗi 30 phút thay vì mỗi giây | Giảm số lượng và độ dày lịch sử | Mẫu ít hơn vẫn có thể mang tín hiệu cá nhân nhạy cảm. |
| **Giới hạn lưu giữ** | Tự động xóa bản ghi chi tiết khi hết mục đích | Giảm thời gian dữ liệu tồn tại | Không giải quyết việc thu thập quá mức trong thời gian dữ liệu còn được giữ. |

Những kỹ thuật này có thể kết hợp. Ví dụ: bỏ trường `precise_location`, chuyển timestamp sự kiện thành ngày, tổng hợp theo khóa học, loại ID cá nhân khỏi bảng báo cáo và đặt hạn lưu. Mỗi lớp giải quyết một phần rủi ro khác nhau.

Cần phân biệt **làm tròn một giá trị** với **giới hạn thông tin mà hệ thống còn giữ**: nếu chỉ làm tròn ở giao diện nhưng API, log và warehouse vẫn chứa dữ liệu gốc, chưa đạt mục tiêu giảm dữ liệu trên toàn bộ luồng.

## 3. Bắt đầu từ quyết định nghiệp vụ: cần độ chính xác đến đâu?

Không có một mức “ít chi tiết” phù hợp cho tất cả tình huống. Hạ độ chính xác quá mức có thể làm tính năng không hoạt động, làm méo kết quả hoặc gây sai lệch quyết định. Cần xác định **mức chi tiết tối thiểu vẫn đáp ứng được mục tiêu đã xác định**.

### 3.1. Bảng quyết định theo mục đích

| Nhu cầu | Thông tin có thể cần | Chi tiết thường không cần cho chính nhu cầu đó |
| --- | --- | --- |
| Hiển thị bài học đang dang dở của một tài khoản | Mã bài và vị trí tiếp tục học của tài khoản đó | Tọa độ, IP chi tiết và bản ghi mọi lần cuộn trang |
| Báo cáo số người hoàn tất khóa theo tháng | Tháng, mã khóa và số người hoàn tất | Email, từng thời điểm nhấn “Hoàn tất” tới mili giây |
| Gợi ý lịch học theo múi giờ | Múi giờ người dùng chọn | Tọa độ GPS liên tục hoặc địa chỉ nhà |
| Thống kê phân bố độ tuổi rộng | Nhóm tuổi phù hợp với mục đích | Ngày, tháng, năm sinh chính xác nếu không có nhu cầu độc lập |
| Gửi email nhắc lịch cá nhân | Địa chỉ email và thời điểm gửi đủ chính xác | Toàn bộ lịch sử truy cập, thanh toán hoặc thông tin thiết bị |
| Phát hiện đăng nhập bất thường | Một số thời điểm, địa chỉ nguồn và tín hiệu bảo mật đủ chi tiết | Sao chép nguyên log an ninh sang kho quảng cáo hoặc báo cáo công khai |
| Đối soát giao dịch và chứng từ | Giá trị tiền và thời điểm chính xác cần cho nghiệp vụ/nghĩa vụ | Làm tròn số tiền làm sai chứng từ hoặc loại bỏ dữ liệu phải lưu hợp lệ |

Các ví dụ là gợi ý thiết kế, **không phải thời hạn, căn cứ hoặc mức chi tiết được pháp luật xác lập sẵn**. Dữ liệu có thể cần độ chính xác cao ở một lớp vận hành nhưng chỉ cần mức tổng hợp trong một báo cáo khác.

### 3.2. Câu hỏi trước khi chọn một mức chi tiết

1. Quyết định cụ thể nào được đưa ra từ dữ liệu này?
2. Nếu thay số chính xác bằng khoảng hoặc nhóm, quyết định đó còn đúng không?
3. Có thể tính kết quả trong service nguồn rồi chỉ truyền kết quả ít chi tiết hơn không?
4. Có trường hợp ngoại lệ thực sự cần độ chính xác cao và quy trình nào xử lý ngoại lệ đó?
5. Ai có thể xem kết quả, kết hợp với nguồn dữ liệu khác hoặc lặp lại truy vấn?
6. Dữ liệu sau khi hạ độ chi tiết sẽ được giữ bao lâu và còn tạo bản sao ở đâu?

Ví dụ, ứng dụng cần biết múi giờ để đề xuất giờ học không cần hỏi GPS. Khi cần định tuyến giao hàng, vị trí chính xác có thể cần trong thời điểm thực hiện giao dịch, nhưng không mặc nhiên phải được chuyển vào hệ thống phân tích học tập hoặc lưu lâu dài.

## 4. Các chiều dữ liệu thường cần giảm độ chi tiết

### 4.1. Thời gian: từ mili giây đến khoảng thời gian phù hợp

Timestamp có độ phân giải cao có thể làm lộ giờ giấc, thói quen sinh hoạt, lịch làm việc hoặc dùng để ghép sự kiện qua nhiều hệ thống.

| Mức | Ví dụ giá trị | Khả năng sử dụng điển hình |
| --- | --- | --- |
| Timestamp chính xác | `2026-11-30T09:08:43.527+07:00` | Điều tra lỗi có giới hạn và giao dịch cần thứ tự chính xác |
| Giờ | `2026-11-30 09:00–09:59` | Phân tích xu hướng tải theo giờ |
| Ngày | `2026-11-30` | Báo cáo số người học hoạt động theo ngày |
| Tuần | `2026-W49` | Báo cáo hoạt động theo tuần |
| Tháng | `2026-11` | Báo cáo hoàn thành khóa theo tháng |

**Cách thực hiện:** lấy khoảng thời gian (`date_trunc`), ghi nhãn tuần/tháng theo quy tắc thống nhất, hoặc tính số sự kiện theo khoảng rồi bỏ timestamp cá nhân trong đích báo cáo.

**Lưu ý kỹ thuật:** múi giờ có thể thay đổi ranh giới ngày/tháng. Ví dụ, một sự kiện xảy ra ở cuối ngày theo UTC có thể thuộc ngày kế tiếp ở Việt Nam. Phải xác định “ngày” là theo múi giờ nào trước khi làm tròn hoặc gộp nhóm, nhất là khi chỉ số phục vụ nghĩa vụ nghiệp vụ hoặc SLA.

Cần giữ thời gian chính xác trong nhật ký an ninh nếu thực sự cần cho điều tra, nhưng đặt riêng quyền truy cập, mục đích và hạn lưu. Đừng sao chép độ chính xác đó sang dashboard chỉ cần xu hướng tháng.

### 4.2. Vị trí: từ tọa độ chính xác đến vùng cần thiết

Tọa độ GPS hoặc chuỗi vị trí liên tục có thể cho biết nhà ở, nơi làm việc, hành trình và những địa điểm người dùng đến. Hạ độ phân giải vị trí có thể bao gồm:

- Chỉ hỏi **quốc gia, tỉnh/thành hoặc múi giờ** thay vì truy cập vị trí thiết bị.
- Chuyển tọa độ sang **vùng địa lý**, ô lưới có kích thước phù hợp hoặc đơn vị hành chính.
- Chỉ ghi **một vị trí theo phiên** khi hợp lý thay vì chuỗi vị trí liên tục.
- Tính chỉ số tổng hợp theo khu vực rồi xóa tọa độ cá nhân khỏi tập báo cáo.

Ví dụ, để thống kê phân bố người học theo tỉnh, màn hình đăng ký có thể cho người học chọn tỉnh. Không cần lấy GPS bằng quyền truy cập thiết bị nếu mục đích không đòi hỏi.

**Cạm bẫy:** vị trí đã làm tròn vẫn có thể rất đặc trưng ở khu vực thưa dân; một ô lưới chứa đúng một người không tạo ra ẩn danh hóa. Có thể cần gộp vùng rộng hơn, kiểm tra số người trong ô và hạn chế người xem.

### 4.3. Tuổi và ngày sinh: từ ngày đầy đủ sang nhóm tuổi

Để hiển thị báo cáo “phân bố người học 18–24, 25–34, 35–44...”, không nhất thiết cần phân phối ngày sinh chính xác tới warehouse. Có thể tạo nhóm tuổi tại nguồn và chỉ xuất nhóm.

Ví dụ minh họa:

| Dữ liệu gốc | Mức chi tiết được dùng cho báo cáo |
| --- | --- |
| Sinh ngày 11/07/1996 | Nhóm 25–34, nếu tính theo mốc tham chiếu phù hợp |
| Sinh ngày 09/02/1982 | Nhóm 35–44, nếu tính theo mốc tham chiếu phù hợp |

**Cảnh báo:** tuổi thay đổi theo thời gian. Quy tắc xác định nhóm tuổi cần ghi **ngày tham chiếu** hoặc mốc tính nhóm. Nếu tính nhóm tuổi một lần rồi lưu vĩnh viễn, báo cáo về sau có thể sai. Trường hợp chỉ cần biết “đủ ngưỡng tuổi để dùng một tính năng”, cân nhắc lưu trạng thái xác minh phù hợp thay vì truyền ngày sinh cho mọi service; nhưng phải đánh giá nhu cầu bằng chứng và quy định áp dụng.

### 4.4. Số liệu: làm tròn, chia khoảng và giới hạn phần đuôi

Nếu tính năng chỉ cần phân loại thời lượng học, có thể dùng `0–10 phút`, `10–30 phút`, `30–60 phút` và `trên 60 phút` thay vì chính xác tới giây.

**Làm tròn:** ví dụ 24,7 phút → 25 phút.  
**Chia khoảng:** ví dụ 24,7 phút → nhóm 10–30 phút.  
**Giới hạn trên (top-coding):** ví dụ “trên 10 giờ” thay cho giá trị rất lớn hoặc hiếm.  
**Giới hạn dưới/bỏ giá trị nhỏ:** chỉ khi phù hợp mục đích và không làm kết quả gây hiểu nhầm.

Không làm tròn những số có yêu cầu chính xác: số tiền giao dịch, dữ liệu phục vụ tính quyền lợi, chỉ số sức khỏe cần độ chính xác lâm sàng, thời gian xử lý yêu cầu pháp lý... nếu làm vậy sẽ phá hỏng mục đích hoặc gây hại. **Giảm độ chi tiết là bài toán tối ưu có ràng buộc**, không phải bắt buộc làm tròn mọi thứ.

### 4.5. Hành vi sử dụng: từ clickstream sang tín hiệu tối thiểu

Một SDK có thể phát hàng trăm sự kiện: di chuột, cuộn trang, mở tab, từng lần dừng video, vị trí con trỏ. Nếu mục đích là đánh giá **tỷ lệ hoàn thành khóa**, tập dữ liệu chi tiết đó có thể vượt nhu cầu.

Những thay thế có thể phù hợp:

- Thay sự kiện mỗi giây bằng `lesson_started` và `lesson_completed`.
- Chỉ giữ số lượt tương tác theo phiên thay vì thứ tự mọi lần tương tác.
- Tính tổng thời gian theo khoảng khi hiển thị biểu đồ về mức sử dụng.
- Gửi tổng số theo nhóm thay vì bản ghi gắn với từng ID vào dashboard quản trị.
- Giảm tần suất telemetry khi mục đích chỉ là xác định xu hướng tải hoặc hiệu năng tổng thể.

Tuy nhiên, đừng làm mất tín hiệu cần để tìm lỗi nghiêm trọng hoặc bảo vệ tài khoản; những luồng cần độ chi tiết cao có thể được kiểm soát **riêng** với quyền, mục đích và lưu giữ khác luồng báo cáo sản phẩm.

### 4.6. Văn bản tự do: giảm nội dung có thể tiết lộ ngoài dự kiến

Trường phản hồi tự do có thể chứa họ tên, số điện thoại, thông tin sức khỏe hoặc chuyện cá nhân dù nhóm sản phẩm chỉ muốn biết **chủ đề lỗi**.

Các lựa chọn gồm dùng nhóm nguyên nhân cố định, phân loại chủ đề tại nguồn, trích đặc trưng ít chi tiết hoặc chỉ xuất số đếm theo loại lỗi. Nếu bắt buộc giữ nguyên văn để giải quyết ticket, cần phân quyền và thời hạn riêng; không mặc định sao chép nguyên văn sang mọi hệ thống phân tích hoặc nhà cung cấp AI.

**Cẩn trọng:** công cụ tự động tóm tắt hoặc phân loại cũng xử lý nội dung gốc, nên chính công cụ đó phải được đánh giá về mục đích, bên nhận, lưu giữ và khả năng làm lộ thông tin.

## 5. Chọn độ chi tiết theo lớp hệ thống, không buộc mọi nơi giữ cùng mức

Một hệ thống phần mềm có thể hợp lý giữ dữ liệu thô ở nơi thực sự cần, đồng thời chỉ tạo bản sao đã giảm chi tiết cho mục đích khác.

~~~mermaid
flowchart LR
    U["Người học<br/>Web / Mobile"] --> A["API và service nghiệp vụ"]
    A --> DB[("Dữ liệu cần thiết<br/>để vận hành tài khoản")]
    A --> T["Bộ biến đổi<br/>giảm độ chi tiết"]
    T --> E["Sự kiện báo cáo<br/>ít trường / ít chi tiết"]
    E --> Q["Analytics Pipeline"]
    Q --> W[("Kho báo cáo<br/>theo nhóm phù hợp")]
    W --> D["Dashboard<br/>theo tháng / vùng"]
    A --> S["Log bảo mật<br/>phạm vi riêng"]
    S --> R["Retention và quyền<br/>truy cập hạn chế"]
    DB --> RIGHTS["Luồng thực hiện<br/>quyền dữ liệu"]
    W --> RIGHTS
    S --> RIGHTS
~~~

Sơ đồ minh họa hai quyết định khác nhau:

1. **Dữ liệu chi tiết được giữ ở đâu và vì sao?** Ví dụ thời điểm đăng nhập chính xác chỉ tồn tại trong hệ thống an ninh theo nhu cầu đã được đánh giá.
2. **Bên nhận cần mức chi tiết nào?** Ví dụ kho báo cáo chỉ có số người hoạt động theo tháng, không cần email hoặc IP.

Giảm dữ liệu trước khi vượt qua **service boundary** giúp hạn chế cả số bản sao cá nhân và rủi ro dùng lại dữ liệu ngoài mục đích. Nhưng pipeline vẫn phải có kiểm soát truy cập và tiêu chí sử dụng hợp lệ; “đã giảm độ chi tiết” không đồng nghĩa “được dùng cho bất kỳ mục đích nào”.

## 6. Ví dụ thực hành: giảm độ chi tiết dữ liệu học tập

### 6.1. Tập dữ liệu gốc

Giả sử Learning Service phát sự kiện khi người học mở bài:

~~~json
{
  "learner_id": "demo-102",
  "lesson_id": "privacy-004",
  "event_type": "lesson_opened",
  "occurred_at": "2026-11-30T09:08:43.527+07:00",
  "duration_seconds": 84.37,
  "ip_address": "192.0.2.15",
  "device_id": "device-demo-52"
}
~~~

Dữ liệu này là **giả định**, với địa chỉ IP thuộc dải dùng cho tài liệu minh họa. Bản gốc có thể hữu ích ở một số luồng phục vụ và bảo mật, nhưng không phù hợp để sao chép nguyên vẹn tới dashboard chỉ muốn biết xu hướng sử dụng theo tháng.

### 6.2. Xác định câu hỏi phân tích

Nhóm vận hành muốn biết: “Mỗi tháng có bao nhiêu học viên duy nhất mở từng khóa học, theo nhóm khóa học?”

Đối với mục tiêu này, kết quả cần `month`, `course_group` và `active_learners`. Không cần export từng ID người học, IP, device ID, timestamp chính xác hoặc thời lượng từng lượt mở.

### 6.3. Tính chỉ số ở vùng có kiểm soát

Ví dụ SQL theo cú pháp PostgreSQL, trên bảng sự kiện giả định có cột `course_group` và timestamp `occurred_at` thuộc kiểu `timestamptz`:

~~~sql
-- Mẫu minh họa; thiết lập múi giờ nghiệp vụ một cách rõ ràng.
WITH monthly_activity AS (
    SELECT
        date_trunc('month', occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh') AS activity_month,
        course_group,
        learner_id
    FROM learning_events
    WHERE event_type = 'lesson_opened'
)
SELECT
    activity_month,
    course_group,
    COUNT(DISTINCT learner_id) AS active_learners
FROM monthly_activity
GROUP BY activity_month, course_group
HAVING COUNT(DISTINCT learner_id) >= 20
ORDER BY activity_month, course_group;
~~~

Ví dụ này **đếm người học duy nhất trong từng nhóm** thay vì đếm tổng lượt mở. Ngưỡng 20 chỉ là giá trị minh họa để tránh xuất bản nhóm quá nhỏ, **không phải ngưỡng bảo đảm ẩn danh** hoặc tiêu chuẩn bắt buộc.

Những giới hạn cần kiểm tra thêm:

- Một nhóm lớn hơn ngưỡng vẫn có thể tiết lộ dữ liệu qua **phép trừ giữa nhiều truy vấn**, báo cáo nhóm con hoặc thay đổi theo thời gian.
- Chỉ báo cáo các nhóm “đủ lớn” có thể tạo **thiên lệch thống kê** nếu nhóm nhỏ bị loại.
- Nếu warehouse vẫn chứa bảng `monthly_activity` có `learner_id` ở dạng chi tiết, kết quả xuất ra ít chi tiết **không có nghĩa pipeline đã loại bỏ hoàn toàn bản sao cá nhân**.
- Hệ thống cần giới hạn tập truy vấn, bộ lọc và khả năng xuất dữ liệu theo thiết kế phù hợp với người nhận.

### 6.4. Kết quả hiển thị

| Tháng | Nhóm khóa học | Học viên hoạt động |
| --- | --- | ---: |
| 2026-09 | Security | 186 |
| 2026-09 | Data | 132 |
| 2026-10 | Security | 204 |
| 2026-10 | Data | 149 |

Số liệu trong bảng chỉ để minh họa. Dashboard có thể trả kết quả đã giảm chi tiết mà không cung cấp danh sách tài khoản đóng góp vào từng giá trị.

### 6.5. Khi vẫn cần dữ liệu chi tiết hơn

Nếu nhiệm vụ là điều tra chính xác vì sao một người học mất tiến độ ở một giây cụ thể, dữ liệu thời gian và danh tính có thể cần ở luồng hỗ trợ. Hãy truy cập qua cơ chế xác minh và phân quyền chuyên biệt, hạn dữ liệu trong phản hồi, ghi bằng chứng xử lý phù hợp và không mở rộng mục đích của kho báo cáo.

**Mục tiêu là phân phối đúng mức chi tiết cho từng hoạt động**, không phá hủy dữ liệu cần thiết để sản phẩm hoạt động hoặc đáp ứng nghĩa vụ hợp lệ.

## 7. Chọn khoảng và ranh giới sao cho hợp lý

“Chia nhóm” không tự động tốt nếu khoảng quá hẹp, ranh giới dễ suy luận hoặc dữ liệu có phân bố lệch.

### 7.1. Khoảng đều và khoảng theo ngữ cảnh

Với thời lượng học, có thể dùng khoảng `0–10`, `10–30`, `30–60`, `>60` phút thay vì chia mọi 5 phút. Quyết định phụ thuộc việc đội sản phẩm cần phân biệt điều gì.

Với vị trí, cùng độ rộng ô lưới có thể chứa hàng nghìn người ở thành phố và chỉ một người ở khu vực thưa dân. Có thể cần vùng thích ứng theo mật độ hoặc giới hạn công bố nhóm nhỏ.

### 7.2. Top-coding và bottom-coding

**Top-coding** gộp mọi giá trị trên một ngưỡng vào một nhóm, ví dụ thời gian học hơn 180 phút thành `>180`. Cách này tránh để số cực lớn và hiếm trở thành dấu nhận diện.

**Bottom-coding** có thể gộp giá trị dưới ngưỡng, ví dụ số lần học `0–2` thành một nhóm nếu việc phân biệt 0, 1, 2 không thiết yếu. Tuy nhiên, nếu 0 và 1 là tín hiệu trực tiếp cho việc hoàn tất một nghĩa vụ hoặc quyền lợi, gộp có thể gây sai kết quả nghiệp vụ.

### 7.3. Làm tròn có thể thay đổi ý nghĩa ở biên

Giả sử điều kiện tính quyền lợi là đạt tối thiểu 60 phút học. Nếu làm tròn 59,6 thành 60 trước khi xét điều kiện, người học có thể được đánh giá khác thực tế.

Một chiến lược hợp lý là **giữ độ chính xác cần cho quyết định hợp lệ tại nơi xử lý quyết định**, rồi chỉ dùng khoảng thời gian trong báo cáo mô tả chung. Không lấy dữ liệu đã lượng tử hóa để thực hiện tác vụ vốn đòi hỏi giá trị gốc.

### 7.4. Theo dõi quy tắc biến đổi

Mỗi trường giảm chi tiết nên có thông tin:

- Quy tắc chuyển đổi và phiên bản.
- Mốc thời gian/múi giờ hoặc hệ quy chiếu.
- Độ rộng khoảng/độ phân giải.
- Cách xử lý giá trị thiếu, giá trị biên và ngoại lệ.
- Mục đích, bên nhận, chủ sở hữu và thời hạn giữ.
- Chất lượng kết quả sau biến đổi và tiêu chí thay đổi quy tắc.

Nếu hai dashboard dùng khác múi giờ hoặc khác ranh giới nhóm tuổi mà không ghi rõ, kết quả có thể mâu thuẫn dù không có lỗi phần mềm.

## 8. Giảm độ chi tiết chưa đủ để ngăn nhận diện lại

Một hệ thống có thể loại địa chỉ email, gom timestamp theo ngày và làm tròn vị trí, nhưng vẫn làm lộ cá nhân khi kết quả kết hợp được với các nguồn thông tin khác.

### 8.1. Nhóm có đúng một người

Ví dụ báo cáo “số người hoàn thành khóa X ở chi nhánh Y trong tuần 48” trả về 1. Nếu người xem biết chỉ có một nhân viên thuộc chi nhánh đó đăng ký khóa, họ có thể suy ra hành vi của nhân viên ấy dù kết quả chỉ là **số đếm**.

### 8.2. Nhóm có nhiều người nhưng thuộc tính hiếm

Một bảng “tỷ lệ học viên 55+ hoàn tất khóa” có thể là chỉ số nhạy cảm nếu nhóm rất nhỏ và người xem biết đặc điểm của những thành viên. Độ rộng nhóm tuổi tự nó không quyết định mức an toàn.

### 8.3. Phép trừ qua các truy vấn

Ví dụ:

| Kết quả được phép xem | Giá trị |
| --- | ---: |
| Số người hoàn thành khóa A trong cả đội | 30 |
| Số người hoàn thành khóa A khi bỏ người M | 29 |

Nếu người xem có thể chắc chắn rằng hai truy vấn chỉ khác đóng góp của M, họ suy ra M đã hoàn thành khóa. Việc **mỗi số lớn hơn một ngưỡng** không ngăn được suy luận này.

Một dashboard có thể phải hạn chế bộ lọc, kết quả bổ sung, số lần truy vấn, quyền xuất và các tổ hợp nhóm nguy hiểm. Trường hợp cần mức bảo vệ mạnh hơn có thể đánh giá các phương pháp thống kê có bảo đảm chính thức, thay vì chỉ ẩn một ô.

### 8.4. Tổ hợp nhiều giá trị ít chi tiết

Một ngày hoạt động, một vùng địa lý và một nhóm tuổi có thể không độc nhất khi xét riêng. Kết hợp **ngày + vùng + nhóm tuổi + khóa học hiếm** có thể đủ để phân biệt một cá nhân trong tổ chức nhỏ.

Tương tự, hai lần công bố số người theo tháng có thể tiết lộ thay đổi ở một nhóm khi chỉ một thành viên vào/ra giữa hai kỳ. Rủi ro phụ thuộc dữ liệu bổ trợ thực tế chứ không chỉ một bảng đơn lẻ.

### 8.5. Ẩn danh hóa là kết luận cần được kiểm tra

**Khi nào có thể xem dữ liệu đã vô danh?** Phải đánh giá khả năng nhận diện cá nhân bằng những phương tiện có khả năng được sử dụng một cách hợp lý, xét kỹ thuật, bên nhận, các nguồn kết hợp, chi phí và bối cảnh. Không thể kết luận “ẩn danh” chỉ dựa trên việc mất tên, giảm dấu thời gian hay tính trung bình.

Nếu vẫn liên kết được bản ghi với tài khoản, tiếp tục quản trị nó như dữ liệu cá nhân theo quy định áp dụng.

## 9. Các lớp kiểm soát khi chia sẻ dữ liệu ít chi tiết hơn

Giảm độ chi tiết là một phần trong bộ kiểm soát, cần kết hợp:

| Lớp | Ví dụ kiểm soát | Mục tiêu |
| --- | --- | --- |
| Giới hạn trường | Không xuất email, IP hoặc ngày sinh khi không cần | Tránh chuyển dữ liệu dư thừa. |
| Giới hạn độ phân giải | Chỉ xuất theo tháng, nhóm tuổi hoặc vùng | Giảm chi tiết nhận diện và suy luận. |
| Giới hạn nhóm | Không công bố ô quá nhỏ; cân nhắc che nhóm bổ sung | Hạn chế tiết lộ cá nhân qua nhóm nhỏ. |
| Giới hạn truy vấn | Chặn tổ hợp bộ lọc hoặc phép trừ làm lộ thông tin | Giảm rủi ro từ nhiều truy vấn hợp lệ riêng lẻ. |
| Giới hạn người xem | Phân quyền dashboard, dataset, export và API | Kiểm soát bối cảnh người nhận. |
| Giới hạn mục đích | Gắn tập dữ liệu với mục đích được duyệt | Tránh dùng lại cho đánh giá cá nhân hoặc tiếp thị ngoài phạm vi. |
| Giới hạn thời gian | TTL, retention và xóa bản sao sau khi hết căn cứ | Không kéo dài rủi ro ngoài nhu cầu. |
| Kiểm tra đối tác | Xác định bên nhận, trường dữ liệu, nơi lưu và điều kiện xử lý | Duy trì trách nhiệm khi chuyển ra ngoài tổ chức. |

Một kỹ thuật có thể cân nhắc trong trường hợp phù hợp là **differential privacy**: thiết kế cơ chế thống kê sao cho ảnh hưởng của việc một cá nhân tham gia vào tập dữ liệu bị giới hạn theo bảo đảm được xác định bằng tham số riêng tư. Đây không đơn giản là “thêm nhiễu ngẫu nhiên vào một bảng”. Cần thiết kế cơ chế, giới hạn đóng góp, quản lý ngân sách riêng tư cho nhiều truy vấn, đánh giá độ hữu ích và triển khai đúng kỹ thuật; không tự tuyên bố bảo đảm chỉ vì có nhiễu.

Tương tự, **k-anonymity** hay ngưỡng kích thước nhóm có thể hữu ích trong một số bối cảnh, nhưng có giới hạn trước đồng nhất thuộc tính, thông tin phụ và các truy vấn kết hợp. Một con số `k` cụ thể không bảo đảm an toàn cho mọi nguồn, mục đích hoặc người nhận.

## 10. Privacy by Design trong pipeline và hợp đồng dữ liệu

Thiết kế tốt làm cho **mức chi tiết được chấp thuận** trở thành quy tắc đầu ra theo mục đích, có người chịu trách nhiệm và được kiểm tra khi thay đổi schema.

### 10.1. Mẫu hợp đồng dữ liệu

~~~yaml
data_product: learning_activity_monthly
source_owner: learning_product_team
subject_type: learner
purpose: monthly_usage_reporting
recipient: internal_reporting_service

source_inputs:
  - learner_ref
  - course_group
  - event_type
  - occurred_at

output_fields:
  - activity_month
  - course_group
  - unique_active_learners

granularity_policy:
  time_bucket: calendar_month
  timezone: Asia/Ho_Chi_Minh
  individual_identifiers_in_output: false
  precise_location_in_output: false
  suppress_small_groups: true
  release_rule: requires_privacy_review

retention:
  raw_source: approved_operational_policy
  published_statistics: approved_reporting_policy
  intermediate_records: delete_after_authorized_processing

governance:
  data_owner: learning_product_team
  privacy_review: required_for_new_filters_or_recipients
  review_triggers:
    - new_output_dimension
    - new_recipient
    - change_in_time_bucket
    - new_join_or_linkage
    - longer_retention
~~~

Các giá trị là **tài liệu minh họa**, không phải chính sách chạy sẵn. Những nhãn như `approved_reporting_policy` phải được thay bằng quy tắc và trách nhiệm đã duyệt. Việc đặt `suppress_small_groups: true` chưa mô tả đầy đủ cơ chế chống truy vấn chéo; cần kiểm tra theo toàn bộ tập kết quả có thể công bố.

### 10.2. Quy trình biến đổi

~~~mermaid
flowchart TD
    A["Xác định mục đích và<br/>mức chi tiết tối thiểu"] --> B["Phân loại dữ liệu<br/>và nguồn xử lý"]
    B --> C["Chọn trường / ranh giới<br/>thời gian, vị trí, số đo"]
    C --> D["Biến đổi tại vùng<br/>có quyền kiểm soát"]
    D --> E["Kiểm thử độ hữu ích<br/>và sai lệch kết quả"]
    E --> F["Kiểm thử rủi ro tiết lộ<br/>nhóm nhỏ, truy vấn chéo"]
    F --> G{"Đáp ứng cả mục đích<br/>và yêu cầu bảo vệ?"}
    G -->|"Chưa"| C
    G -->|"Có"| H["Xuất dữ liệu giới hạn<br/>sang bên nhận được duyệt"]
    H --> I["Giám sát, lưu giữ,<br/>xóa và đánh giá lại"]
~~~

Quy trình nên được tích hợp vào review thiết kế và thay đổi dữ liệu. Nếu một nhóm muốn xuất thêm `age_band`, `province` hoặc `day` vào một báo cáo vốn chỉ theo tháng, điều đó có thể tạo tổ hợp hiếm hoặc giảm kích thước nhóm. Mỗi **chiều phân tích bổ sung** phải được xem như thay đổi có khả năng tăng rủi ro, dù giá trị của chiều đó đã được làm thô.

### 10.3. Không để dữ liệu thô rò qua đường phụ

Các lỗi thường gặp:

- API trả bảng đã giảm độ chi tiết nhưng ghi nguyên request/response body vào log.
- Frontend hiển thị tháng nhưng JSON vẫn chứa timestamp chính xác.
- Dashboard chỉ xem được dữ liệu tổng hợp, nhưng nút **Export raw CSV** vẫn hoạt động.
- Query tổng hợp tạo bảng tạm chứa ID cá nhân rồi giữ nhiều năm.
- Bộ nhớ đệm lưu kết quả của truy vấn từng người dù màn hình chỉ cần chỉ số.
- Event broker phát payload gốc cho mọi consumer trước khi một service về sau mới làm tròn.
- Hệ thống sao lưu hoặc môi trường thử nghiệm còn bản sao chi tiết, không có hạn lưu và quyền riêng.

Đường đi an toàn cần dựa trên **data mapping**: biết thông tin nào qua API, queue, log, backup, warehouse và nhà cung cấp, chứ không chỉ nhìn output của một hàm biến đổi.

## 11. Đánh đổi giữa quyền riêng tư và chất lượng dữ liệu

Giảm độ chi tiết có thể làm thay đổi ý nghĩa của dữ liệu. Cần đo cả **mức giảm rủi ro** lẫn **chất lượng quyết định** thay vì coi dữ liệu càng thô càng tốt trong mọi trường hợp.

### 11.1. Các loại sai lệch thường xảy ra

| Hiện tượng | Ví dụ | Cách giảm sai lệch |
| --- | --- | --- |
| Mất thông tin về đỉnh tải | Chỉ giữ lượt truy cập theo tháng nên không thấy nghẽn lúc 9h | Lưu thống kê hiệu năng theo giờ ở luồng vận hành nếu cần. |
| Lệch ranh giới | Sự kiện lúc sát 00:00 thuộc hai ngày khác nhau theo múi giờ | Dùng một quy tắc múi giờ và phiên bản hóa cách tính. |
| Sai quyết định ngưỡng | 59,8 phút làm tròn thành 60 cho điều kiện hoàn tất | Tính điều kiện bằng giá trị gốc ở service có quyền; chỉ làm tròn để hiển thị. |
| Phân bố bị che | Chỉ công bố trung bình nên không thấy nhóm ngoại lệ | Cân nhắc phân vị hoặc khoảng phân bố phù hợp, kiểm soát nhóm nhỏ. |
| Mất thông tin nhóm hiếm | Gộp các nhóm khác nhau làm mất tình huống cần được hỗ trợ | Đánh giá mức chi tiết theo mục tiêu và biện pháp bảo vệ thay thế. |
| Bias do loại nhóm nhỏ | Báo cáo bỏ các chi nhánh ít người | Chú thích phạm vi, gộp vùng hoặc dùng phương pháp thống kê phù hợp. |
| Không thể giải thích thay đổi | Đổi cách chia nhóm nhưng không lưu phiên bản | Ghi phương pháp, hiệu lực và thay đổi schema. |

### 11.2. Đo khả năng sử dụng được của dữ liệu

Với báo cáo hoàn thành khóa học, có thể so sánh:

- Kết quả tính từ dữ liệu thô trong vùng kiểm soát với kết quả từ dữ liệu theo tháng.
- Sai số do làm tròn số đo hoặc do gộp nhóm.
- Khả năng phát hiện các sự cố vận hành cần thiết.
- Tỷ lệ nhóm bị ẩn, phân bố nhóm còn lại, tính đại diện.
- Rủi ro tái nhận diện từ các tập báo cáo đã công bố và nguồn có thể liên kết.
- Lợi ích bảo mật và riêng tư khi giảm số bản ghi, trường và điểm nhận.

Cần đặt tiêu chí chấp nhận theo mục đích, ví dụ “báo cáo tỷ lệ hoàn thành theo tháng chính xác tới mức cần cho quyết định quản trị” thay vì tuyên bố mọi độ lệch dưới một tỷ lệ cố định đều chấp nhận được.

## 12. Độ chi tiết và quyền của chủ thể dữ liệu

Giảm độ chi tiết ảnh hưởng đến khả năng tìm, sửa, xuất và xóa dữ liệu. Cần phân biệt các lớp:

1. **Dữ liệu gốc còn gắn tài khoản:** phải được quản lý theo quyền áp dụng; nếu có yêu cầu đủ điều kiện, cần truy tìm ở hệ thống đang lưu.
2. **Dữ liệu đã làm thô nhưng vẫn gắn tài khoản:** vẫn có thể là dữ liệu cá nhân; cần đưa vào luồng thực hiện quyền.
3. **Dữ liệu tổng hợp có khả năng liên kết ngược:** cần đánh giá bối cảnh và khả năng tìm bản ghi/đóng góp của người liên quan.
4. **Dữ liệu đã được xác định không còn khả năng nhận diện hợp lý:** cần có cơ sở đánh giá, không kết luận chỉ vì không lưu `learner_id` ở bảng đầu ra.

Ví dụ người học yêu cầu xóa lịch sử hoạt động đủ điều kiện. Nếu `Learning DB` đã xóa nhưng `Analytics Warehouse` còn bảng theo ngày gắn mã học viên, quy trình chưa hoàn tất trong phạm vi đó. Nếu kho chỉ lưu số tổng hợp đã được đánh giá là thực sự vô danh, cách xử lý có thể khác và cần được xác định theo bối cảnh, không suy đoán trước.

### Khi tổng hợp làm khó việc sửa/xóa

Sau khi xóa mối liên kết đến từng cá nhân, một số giá trị thống kê không thể chỉnh riêng đóng góp của một người. Đây có thể là đặc tính hợp lý của thống kê vô danh, nhưng quy trình phải được thiết kế và đánh giá **trước khi biến đổi**. Nếu tổ chức vẫn có nghĩa vụ sửa/xóa theo luật áp dụng, cần chọn kiến trúc đáp ứng được yêu cầu, ví dụ tính lại chỉ số từ nguồn có kiểm soát khi thích hợp hoặc xử lý thống kê theo cơ sở được đánh giá.

Quản lý quyền phải phân biệt rõ dữ liệu được giữ theo mục đích nào, đâu là ngoại lệ hợp lệ và kết quả xử lý trong từng hệ thống. **Không nên ghi “đã xóa mọi dữ liệu”** nếu vẫn còn bản sao hoặc đầu ra có thể liên hệ đến cá nhân.

## 13. Giảm độ chi tiết khi chia sẻ cho đối tác hoặc công bố

Nội bộ và công khai có thể cần chính sách khác nhau. Một bảng theo ngày và chi nhánh có thể dùng được trong một nhóm được cấp quyền hẹp nhưng không phù hợp để đăng công khai.

### 13.1. Ba tầng bên nhận minh họa

| Tầng nhận | Dữ liệu cân nhắc cung cấp | Kiểm soát bổ sung |
| --- | --- | --- |
| Service nghiệp vụ trực tiếp | Trường và độ chính xác cần cho thao tác | Xác thực, phân quyền theo tài nguyên và mục đích, thời hạn lưu. |
| Nhóm phân tích nội bộ | Chỉ số tổng hợp, thời gian theo tuần/tháng hoặc nhóm cần thiết | Phân quyền theo dataset, review truy vấn, chống truy vấn suy luận, quản lý export. |
| Đối tác / công bố rộng | Số liệu tổng hợp ở mức chi tiết được đánh giá riêng cho bên nhận | Kiểm tra khả năng liên kết với nguồn ngoài, ngưỡng công bố, giới hạn hợp đồng và quyền sử dụng. |

Cần xác định vai trò bên nhận, mục đích, cơ sở xử lý và minh bạch đối với cá nhân. **Dữ liệu ít chi tiết hơn không tự hợp thức hóa việc chia sẻ hoặc mục đích mới.**

### 13.2. Thêm bộ lọc làm tăng rủi ro

Một dashboard chỉ có `month` và `course_group` có thể tạo nhóm đủ lớn. Khi đối tác yêu cầu thêm `province`, `age_band` và `job_title`, mỗi tổ hợp có thể thu nhỏ nhóm. Do đó, **phải đánh giá tổng hợp toàn bộ các chiều được phép kết hợp**, không chỉ việc từng cột đã được làm thô.

### 13.3. Đánh giá khả năng người nhận liên kết dữ liệu

Bên nhận có thể có danh sách nhân viên, lịch đào tạo, thông tin địa bàn hoặc số liệu từ các lần công bố trước. Những nguồn này có thể làm tăng khả năng nhận diện lại. Chính sách công bố cần dựa trên bối cảnh và năng lực hợp lý của người nhận, không chỉ schema file xuất.

## 14. Đánh giá tác động quyền riêng tư khi thay đổi mức chi tiết

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** có thể hỗ trợ đánh giá tác động trước khi một tính năng mới thu thập, phân tích hoặc chia sẻ dữ liệu chi tiết. Việc DPIA có bắt buộc hay không và tiêu chí áp dụng phụ thuộc khu vực pháp lý, loại dữ liệu và hình thức xử lý.

Những thay đổi nên được xem xét kỹ gồm:

- Từ nhóm theo tháng chuyển thành dữ liệu theo ngày/giờ hoặc realtime.
- Từ vị trí tỉnh/thành chuyển sang tọa độ GPS, lịch sử di chuyển hoặc vị trí liên tục.
- Từ kết quả tổng hợp chuyển thành gắn nhãn hoặc dự đoán cho từng cá nhân.
- Thêm nhiều chiều lọc có thể tạo nhóm hiếm hoặc tái nhận diện.
- Mở quyền export bản ghi từ dashboard tổng hợp.
- Gửi dữ liệu gốc cho vendor để họ tự tổng hợp, thay vì tổng hợp trong hệ thống nguồn.
- Kéo dài thời gian giữ dữ liệu thô hoặc tạo kho dữ liệu mới.
- Kết hợp nhiều tập dữ liệu làm tăng khả năng nhận diện hoặc suy luận nhạy cảm.

### Ví dụ bảng rủi ro

| Đề xuất | Tác động có thể xảy ra | Biện pháp giảm thiểu |
| --- | --- | --- |
| Ghi chính xác thời gian từng lần học trong warehouse | Lộ nếp sinh hoạt và khả năng ghép hoạt động giữa các hệ thống | Chuyển thành ngày/tháng cho báo cáo; giữ timestamp chi tiết ở nguồn cần thiết. |
| Thống kê theo ô vị trí rất nhỏ | Có thể xác định học viên ở khu vực thưa dân | Gộp vùng theo mật độ, hạn kết quả nhóm nhỏ, kiểm soát truy vấn. |
| Thêm nhóm tuổi + khóa học + chi nhánh | Làm xuất hiện tổ hợp hiếm | Kiểm tra kích thước nhóm thực tế, nhóm bù và nguồn liên kết. |
| Tăng độ chính xác đo hành vi cho mô hình | Hồ sơ cá nhân chi tiết hơn, khó giải thích và quản lý | Chứng minh nhu cầu từng đặc trưng, hạn nguồn, PIA phù hợp và giám sát kết quả. |
| Gửi raw event cho đối tác để “họ tự tổng hợp” | Bên thứ ba nhận dữ liệu nhiều hơn mục đích đầu ra | Tổng hợp tại nguồn, chỉ gửi kết quả và đánh giá bên nhận. |

Một đánh giá có trách nhiệm cần ghi: mục đích, loại cá nhân và dữ liệu, luồng, các phương án ít chi tiết hơn, tác hại có thể phát sinh, biện pháp bảo vệ, rủi ro còn lại, người quyết định và điều kiện đánh giá lại.

## 15. Tình huống xuyên suốt: từ nhật ký học tập đến báo cáo quản trị

**Bối cảnh:** một nền tảng học tập có 100.000 tài khoản. Nhóm đào tạo cần báo cáo xu hướng hoàn thành khóa học theo tháng và vùng hoạt động. Hệ thống hiện có log từng lượt mở bài với timestamp chính xác, IP và ID tài khoản.

### Thiết kế chưa phù hợp

1. Sao chép toàn bộ log vào kho phân tích.
2. Dùng dịch vụ tra IP để suy ra vị trí chính xác cho từng người.
3. Giữ timestamp mili giây và `user_id` lâu dài “để dễ phân tích lại”.
4. Cấp cho mọi quản lý quyền lọc theo ngày, bài học, địa bàn nhỏ và độ tuổi.
5. Cho tải CSV chi tiết và chia sẻ bản xuất với đối tác.
6. Chỉ làm tròn dữ liệu trong biểu đồ hiển thị.

Dù quyền truy cập được quản lý, thiết kế này vẫn chứa nhiều dữ liệu chi tiết hơn nhu cầu báo cáo, tăng khả năng theo dõi và suy luận cá nhân.

### Thiết kế có kiểm soát

**Bước 1:** xác định rõ đầu ra: số người học và tỷ lệ hoàn thành theo **tháng** và **vùng đủ rộng**. Kiểm tra xem có cần địa bàn hay chỉ nhóm khóa học; không tự bổ sung IP.

**Bước 2:** tính kết quả ở vùng dữ liệu có quyền truy cập hẹp, chỉ dùng các trường phục vụ mục đích. Ưu tiên lựa chọn vùng do người học cung cấp cho nhu cầu phù hợp thay vì suy ra vị trí chi tiết từ IP.

**Bước 3:** xuất bản bảng chỉ số theo nhóm, hạn chế các chiều phân tách và kiểm tra nguy cơ nhận diện lại. Ghi quy tắc vùng, múi giờ và ngưỡng báo cáo.

**Bước 4:** giới hạn truy vấn và tải dữ liệu: người xem không thể lấy lại raw event chỉ vì có quyền xem dashboard tổng hợp.

**Bước 5:** đặt chính sách riêng cho log bảo mật, dữ liệu vận hành, tập trung gian và bảng báo cáo; kiểm tra bản sao tại cache, search, warehouse, backup và vendor.

**Bước 6:** xác định căn cứ, mục đích và thông báo liên quan; thiết kế đường thực hiện quyền của chủ thể dữ liệu theo điều kiện áp dụng.

**Bước 7:** khi phát sinh yêu cầu hiển thị theo ngày, quận hoặc cá nhân, mở đánh giá lại về nhu cầu, tác động và các giải pháp ít xâm phạm trước khi sửa schema.

### Đối chiếu trước và sau

| Khía cạnh | Thiết kế ban đầu | Thiết kế điều chỉnh |
| --- | --- | --- |
| Thời gian | Mili giây ở kho phân tích và báo cáo | Tháng ở đầu ra, thời gian chi tiết chỉ tại luồng thực sự cần |
| Vị trí | Suy luận IP và tạo địa điểm chính xác | Chỉ dùng vùng cần thiết, đánh giá nhóm nhỏ |
| Định danh | `user_id` xuất hiện trong CSV báo cáo | Đầu ra tổng hợp không chứa ID khi mục đích không cần |
| Truy vấn | Tự do lọc đến nhóm cực nhỏ | Giới hạn chiều và kiểm tra rủi ro suy luận |
| Chia sẻ | Truyền dữ liệu thô để đối tác tự tính | Ưu tiên tính tại nguồn, chỉ chuyển kết quả phù hợp |
| Lưu giữ | Không có hạn riêng từng bản sao | Có chủ sở hữu, thời hạn/tiêu chí và quy trình xóa |
| Quyền dữ liệu | Khó tìm bản sao khi có yêu cầu | Có data map và quy trình xử lý theo loại bản sao |

**Kết luận tình huống:** giảm độ chi tiết hiệu quả đòi hỏi thay đổi **đường dữ liệu và hợp đồng đầu ra**, không chỉ đổi cách trình bày biểu đồ.

## 16. Checklist áp dụng trước khi triển khai

### Mục đích và chọn mức chi tiết

- [ ] Mục đích xử lý được mô tả cụ thể, có chủ sở hữu và bối cảnh sử dụng.
- [ ] Đã đánh giá **không thu thập** trường không cần trước khi cân nhắc làm thô.
- [ ] Đã xác định mức thời gian, vị trí, tuổi, số đo và hành vi tối thiểu đủ dùng.
- [ ] Có mô tả ranh giới, múi giờ, khoảng giá trị và cách xử lý ngoại lệ.
- [ ] Đã đo tác động tới độ chính xác, chất lượng quyết định và nhóm hiếm.

### Kiến trúc và bảo vệ

- [ ] Biến đổi diễn ra trước khi tạo các bản sao hoặc truyền tới bên nhận không cần dữ liệu thô.
- [ ] API, event, log, queue, DLQ, cache, dashboard và export tuân thủ mức chi tiết đã duyệt.
- [ ] Dữ liệu chi tiết còn cần thiết được lưu riêng, hạn quyền và thời gian giữ.
- [ ] Có kiểm tra nhóm nhỏ, truy vấn chéo, phép trừ và khả năng liên kết với nguồn khác.
- [ ] Đã xác định nơi nhận nội bộ/bên ngoài và điều kiện chia sẻ phù hợp.
- [ ] Có phân quyền, mã hóa, giám sát và bảo vệ dữ liệu khi truyền/lưu.

### Vòng đời và quản trị

- [ ] Có chính sách retention và xóa/ẩn danh cho dữ liệu gốc, trung gian, báo cáo và backup.
- [ ] Luồng thực hiện quyền dữ liệu có thể truy vết tới bản sao vẫn gắn với cá nhân.
- [ ] Có tài liệu biến đổi, phiên bản quy tắc, người duyệt và ngày đánh giá lại.
- [ ] Thay đổi độ phân giải, thêm chiều lọc hoặc bên nhận mới đều kích hoạt review.
- [ ] Đã xem xét PIA/DPIA khi hoạt động mới có rủi ro đáng kể hoặc thuộc trường hợp phải đánh giá theo quy định áp dụng.

## 17. Bài tập tự kiểm tra

**Tình huống:** nhóm quản lý muốn xem “tỷ lệ học viên hoàn thành khóa Privacy theo địa phương và tuần”. Dữ liệu nguồn có ngày sinh, IP, GPS từ mobile, ID tài khoản, dấu thời gian mili giây và tiến độ. Đội báo cáo đề xuất chỉ thay ngày sinh bằng tuổi, làm tròn GPS tới ba chữ số thập phân, timestamp thành ngày; sau đó cho tự do lọc theo tuổi, địa phương, tuần và khóa.

**Câu hỏi:**

1. Mục đích báo cáo thật sự cần những trường và mức chi tiết nào?
2. Làm tròn GPS và đổi ngày sinh thành tuổi đã đủ giảm rủi ro chưa?
3. Vì sao tổ hợp bộ lọc vẫn có thể nhận diện một người?
4. Dữ liệu gốc nên được giữ ở đâu và theo kiểm soát nào nếu có nhu cầu hợp lệ khác?
5. Cần kiểm thử gì trước khi công bố dashboard và quyền xuất dữ liệu?
6. Nếu một đối tác yêu cầu CSV chi tiết để “họ tự tổng hợp”, nên đánh giá và thiết kế lại như thế nào?

### Gợi ý đáp án

- **Mục đích:** bắt đầu từ khóa, số người đủ điều kiện, số hoàn thành, tuần và vùng cần thiết; xem có thật cần tuổi hoặc GPS không.
- **Giảm dữ liệu:** ưu tiên bỏ GPS nếu không cần; dữ liệu theo vùng do người dùng chọn hoặc dữ liệu tổng hợp phù hợp có thể tốt hơn tọa độ làm tròn.
- **Rủi ro:** tổ hợp tuần + vùng nhỏ + tuổi + khóa có thể tạo nhóm một người; nhiều truy vấn và nhóm bù có thể tiết lộ giá trị.
- **Dữ liệu gốc:** nếu có mục đích riêng phù hợp thì lưu trong vùng có quyền và hạn giữ riêng; không sao chép toàn bộ sang báo cáo.
- **Thử nghiệm:** kiểm tra độ chính xác thống kê, nhóm nhỏ, truy vấn chéo, khả năng xuất/tra cứu ngược, bản sao và khả năng thực hiện quyền.
- **Chia sẻ:** làm rõ vai trò đối tác, mục đích, căn cứ và minh bạch, giảm payload ở nguồn, chỉ gửi đầu ra phù hợp nếu được phép; đánh giá nghĩa vụ và rủi ro của bên nhận.

## Ghi nhớ

**Giảm độ chi tiết của dữ liệu là chọn mức thông tin vừa đủ cho một mục đích cụ thể**: chỉ dùng tháng nếu không cần giây, vùng nếu không cần tọa độ, khoảng nếu không cần số chính xác, và thống kê nếu không cần bản ghi cá nhân. Biện pháp này giúp giảm bề mặt rủi ro trong toàn bộ vòng đời dữ liệu, nhưng **không tự tạo ẩn danh hóa, không thay thế kiểm soát mục đích, quyền của cá nhân, phân quyền hoặc đánh giá tác động**. Kết quả tốt nhất đến từ việc xác định mức chi tiết ngay khi thiết kế, biến đổi trước khi chia sẻ, kiểm tra khả năng nhận diện lại và quản lý mọi bản sao còn tồn tại.
