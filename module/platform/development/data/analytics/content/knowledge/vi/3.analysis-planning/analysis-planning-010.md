# Thống nhất cách bàn giao, sử dụng và đánh giá tác động của kết quả

Một dự án phân tích dữ liệu không tạo giá trị chỉ vì đã xuất báo cáo, hoàn thành notebook Python hoặc gửi liên kết dashboard. Kết quả phải **đến đúng người**, được **diễn giải và sử dụng đúng cách**, hỗ trợ một **quyết định cụ thể**, rồi được **đánh giá bằng kết quả kinh doanh**. Nếu không thống nhất các bước này trước khi phân tích, nhóm dữ liệu dễ bàn giao một sản phẩm đúng về kỹ thuật nhưng không ai sử dụng, hoặc người sử dụng lại hiểu các tương quan thành quan hệ nhân quả.

Bài thuộc chương **Kế hoạch phân tích** của học phần **DATA_ANALYTICS**. Học phần hướng đến việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này tập trung vào **hợp đồng bàn giao và sử dụng kết quả**, cùng cách xác định trước việc **đo lường tác động** của các quyết định dựa trên phân tích.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **hoàn thành phân tích**, **bàn giao được chấp nhận**, **sử dụng trong quyết định**, **triển khai hành động** và **tác động thực tế**.
2. Lập thỏa thuận bàn giao gồm người nhận, quyết định cần hỗ trợ, định dạng sản phẩm, thời điểm, quyền truy cập, tiêu chí nghiệm thu và cơ chế cập nhật.
3. Thiết kế gói kết quả có thể diễn giải và tái lập: định nghĩa KPI, phương pháp, dữ liệu, giả định, độ bất định, giới hạn và đề xuất hành động.
4. Chọn chỉ số đo việc sử dụng kết quả và phân biệt nó với chỉ số kết quả kinh doanh.
5. Lập kế hoạch đánh giá tác động có đối chứng phù hợp, nhận diện khi nào chỉ có thể mô tả thay đổi mà chưa suy ra nguyên nhân.
6. Thống nhất trách nhiệm, vòng phản hồi và điều kiện dừng, sửa hoặc mở rộng việc sử dụng kết quả.

## 2. Phân biệt năm trạng thái của một kết quả phân tích

Giả sử nhóm phân tích xác định được rằng nhiều khách rời khỏi trang sản phẩm thuê thiết bị khi ngày họ chọn không còn lịch trống. Việc xuất biểu đồ chỉ là bước đầu. Có thể xảy ra các trạng thái sau:

| Trạng thái | Câu hỏi kiểm tra | Bằng chứng cần có |
|---|---|---|
| **1. Sẵn sàng bàn giao** | Kết quả đã đúng phạm vi, tái lập được và trình bày rõ chưa? | Bản phân tích, định nghĩa KPI, kiểm tra dữ liệu, giới hạn kết luận |
| **2. Được tiếp nhận** | Người ra quyết định có xem và chấp nhận sản phẩm không? | Phiên bàn giao, xác nhận tiêu chí nghiệm thu và các điểm cần sửa |
| **3. Được sử dụng** | Kết quả có được viện dẫn khi lựa chọn hành động không? | Nhật ký quyết định, ghi nhận phương án được chọn và lý do |
| **4. Được triển khai** | Hành động đã đi vào sản phẩm hoặc vận hành chưa? | Mốc triển khai, nhóm người dùng áp dụng, log tính năng |
| **5. Tạo tác động** | Hành động làm chỉ số thay đổi bao nhiêu so với kịch bản không hành động? | Đánh giá nhân quả phù hợp, độ bất định, tác dụng phụ và chi phí |

Năm trạng thái liên quan nhưng **không thay thế cho nhau**. Nhiều lượt xem dashboard không chứng minh quyết định đã tốt hơn. Sau khi triển khai, tỷ lệ đặt thuê tăng cũng chưa đủ để kết luận chính khuyến nghị của nhóm phân tích gây ra mức tăng đó.

Có thể hình dung chuỗi kết quả:

~~~mermaid
flowchart LR
    A["Phân tích có chất lượng"] --> B["Bàn giao và tiếp nhận"]
    B --> C["Quyết định dùng bằng chứng"]
    C --> D["Hành động được triển khai"]
    D --> E["Kết quả kinh doanh"]
    D --> F["Đo lường và học lại"]
    E --> F
    F --> C
~~~

Khi thiết kế kế hoạch, cần đặt thước đo cho **cả quá trình sử dụng** và **kết quả cuối**. Nếu bỏ qua các bước trung gian, việc đánh giá thất bại sẽ rất mơ hồ: không rõ do phân tích thiếu chất lượng, người nhận không hiểu, hành động không được triển khai hay can thiệp thực sự không hiệu quả.

## 3. Thống nhất “hợp đồng sử dụng kết quả” trước khi phân tích

Một bản thỏa thuận ngắn giữa nhóm dữ liệu và bên sử dụng kết quả thường có giá trị hơn một yêu cầu mơ hồ kiểu “hãy làm dashboard”. Nó phải nêu cụ thể:

| Thành phần | Nội dung cần chốt | Ví dụ trong nền tảng đặt thuê |
|---|---|---|
| **Quyết định** | Ai cần chọn điều gì? | Trưởng nhóm sản phẩm quyết định có thử gợi ý ngày thuê thay thế hay không |
| **Thời điểm quyết định** | Cần kết quả vào khi nào, có quyết định lặp lại không? | Trước buổi lập kế hoạch tính năng của kỳ kế tiếp |
| **Câu hỏi phân tích** | Điều gì phải biết để đưa ra quyết định? | Tỷ lệ bỏ dở có tập trung ở phiên gặp ngày không còn lịch trống không? |
| **Phạm vi** | Đơn vị, dân số, khoảng thời gian, kênh và ngoại lệ | Người dùng đủ điều kiện xem trang thiết bị, bốn tuần gần nhất |
| **Sản phẩm bàn giao** | Tài liệu, bảng dữ liệu, notebook, dashboard hoặc điểm dự báo nào? | Bản tóm tắt quyết định, bảng funnel và phụ lục phương pháp |
| **Tiêu chí nghiệm thu** | Thế nào là đủ tin cậy và đủ rõ để dùng? | KPI đối soát đúng; định nghĩa mẫu số; có độ bất định và giới hạn |
| **Cách sử dụng** | Ai xem, xem ở đâu, diễn giải và hành động theo quy tắc nào? | Product review dùng bảng bằng chứng để chọn thử nghiệm |
| **Chủ sở hữu** | Ai chịu trách nhiệm phê duyệt, vận hành, theo dõi? | Product owner quyết định; analyst xác minh số liệu; engineering triển khai |
| **Đánh giá tác động** | Đo kết quả nào, so với ai, trong bao lâu? | Thử nghiệm A/B, tỷ lệ đặt thuê sau 7 ngày và chỉ số bảo vệ |
| **Bảo trì và phản hồi** | Khi nguồn dữ liệu, nghiệp vụ hoặc nhu cầu đổi thì làm gì? | Ghi vấn đề trong decision log, kiểm tra định nghĩa, phát hành phiên bản mới |

### Mẫu thỏa thuận có thể dùng ngay

> **Vấn đề:** Khách gặp lịch thuê không khả dụng có thể bỏ quá trình đặt thuê.
>
> **Quyết định cần hỗ trợ:** Có nên phát triển và thử nghiệm gợi ý ngày thay thế?
>
> **Người quyết định:** Product owner. **Người sử dụng bổ sung:** nhóm vận hành và kỹ thuật.
>
> **Sản phẩm:** bản tóm tắt một trang, bảng funnel có bộ lọc, phụ lục dữ liệu/phương pháp.
>
> **Điều kiện chấp nhận:** định nghĩa đúng người dùng và phiên; số liệu đối soát với hệ thống đơn; nêu hạn chế do thiếu tracking hoặc thiên lệch chọn mẫu; ghi mức độ chắc chắn của từng phát hiện.
>
> **Hành động sau bàn giao:** nếu bằng chứng mô tả đủ để ưu tiên tính năng, tạo kế hoạch A/B; chưa kết luận hiệu quả nhân quả từ báo cáo mô tả.
>
> **Đánh giá:** theo dõi tính năng được triển khai và tác động lên tỷ lệ đặt thuê trong 7 ngày, tỷ lệ hủy đơn, lỗi đặt và chi phí.
>
> **Cập nhật:** chủ sở hữu ghi quyết định, trạng thái triển khai và lý do thay đổi vào nhật ký quyết định.

Mẫu này minh họa sự **liên kết từ câu hỏi đến hành động và đánh giá**. Thời gian và ngưỡng nghiệm thu trong dự án thực tế phải được các bên thỏa thuận dựa trên nhu cầu, khả năng đo và nguồn lực.

## 4. Thiết kế gói bàn giao đúng người, đúng mức chi tiết

Không có một định dạng phù hợp cho mọi người nhận. Người quản lý cần điều có thể quyết định; người vận hành cần hướng dẫn áp dụng; chuyên viên dữ liệu cần đủ thông tin để tái lập và kiểm tra.

| Thành phần bàn giao | Người dùng chính | Nội dung tối thiểu |
|---|---|---|
| **Tóm tắt quyết định (decision brief)** | Người phê duyệt | Câu hỏi, kết luận, độ chắc chắn, phương án, lợi ích/rủi ro, quyết định đề nghị |
| **Phần bằng chứng** | Product, vận hành, analyst | KPI, phân khúc, đồ thị, kích thước mẫu, độ bất định, kết quả kiểm tra tính nhạy |
| **Phụ lục phương pháp** | Analyst, reviewer | Đơn vị phân tích, thời gian, lọc dữ liệu, biến, công thức, phương pháp, giả định |
| **Tài sản tái lập** | Analyst, kỹ thuật dữ liệu | Câu truy vấn, mã Python/R, phiên bản dữ liệu, môi trường chạy, thông số và đầu ra đối soát |
| **Hướng dẫn sử dụng** | Người vận hành | Khi nào dùng, ngưỡng áp dụng, cách xử lý ngoại lệ, trường hợp không nên dùng |
| **Kế hoạch đo tác động** | Chủ quyết định, analyst | Chỉ số chính, chỉ số bảo vệ, nhóm so sánh, thời gian, phương pháp phân tích |
| **Nhật ký bàn giao/ra quyết định** | Các bên | Phiên bản, người tiếp nhận, phản hồi, quyết định, ngày triển khai, người phụ trách |

Gói bàn giao phải trả lời được bốn câu hỏi trong một lần đọc: **Đã tìm thấy gì? Tin được tới đâu? Nên cân nhắc làm gì? Sau khi làm sẽ biết có hiệu quả bằng cách nào?**

### 4.1. Viết kết luận theo mức độ bằng chứng

Một cấu trúc rõ ràng cho từng phát hiện:

1. **Quan sát:** “Tỷ lệ bắt đầu đặt thấp hơn ở các phiên hiển thị lịch không khả dụng.”
2. **Bằng chứng:** chỉ số cụ thể, khoảng thời gian, kích thước mẫu, phân khúc và các bước kiểm tra.
3. **Giới hạn:** trạng thái sẵn hàng có thể liên quan đến nhu cầu, thời điểm và loại thiết bị; đây là dữ liệu quan sát.
4. **Hàm ý:** ưu tiên kiểm tra trải nghiệm chọn ngày thuê hoặc đánh giá thêm các nhóm bị ảnh hưởng.
5. **Hành động/kiểm chứng:** thiết kế thử nghiệm để biết gợi ý ngày thay thế có làm tăng tỷ lệ đặt thuê hay không.

Tránh từ ngữ như “chắc chắn do” hoặc “đã chứng minh” khi chỉ có so sánh tương quan. Với mô hình dự báo, cần bàn giao chất lượng dự báo ngoài mẫu, mức hiệu chỉnh xác suất và điều kiện mô hình có thể giảm chất lượng; không dùng tầm quan trọng đặc trưng để tuyên bố nhân quả.

### 4.2. Chọn kênh bàn giao theo nhịp quyết định

| Tình huống | Định dạng gợi ý | Cơ chế sử dụng và kiểm soát |
|---|---|---|
| Một quyết định chiến lược ít lặp lại | Decision brief + phiên trao đổi | Người quyết định xác nhận phương án, giả định và bước tiếp theo |
| Theo dõi KPI hàng tuần | Dashboard có định nghĩa và ngày làm mới | Có chủ sở hữu chỉ số, ngưỡng cảnh báo, kênh phản hồi khi dữ liệu lệch |
| Khuyến nghị tác nghiệp lặp lại | Bảng ưu tiên hoặc danh sách hành động | Có quy tắc áp dụng, ghi nhận người xử lý và lý do bỏ qua |
| Mô hình dự báo đưa vào quy trình | Đầu ra dự báo/điểm rủi ro + hướng dẫn | Có phiên bản mô hình, giám sát chất lượng, ngưỡng và phương án dự phòng |
| Phân tích thử nghiệm | Báo cáo phương pháp và kết quả + quyết định rollout | Đánh giá chỉ số chính, tác dụng phụ, độ bất định và điều kiện mở rộng |

Không nên cập nhật dashboard mỗi giờ nếu quyết định chỉ được đưa ra mỗi tháng. Ngược lại, một báo cáo PDF phát hành một lần không đủ cho quy trình cần trạng thái đơn hàng thay đổi liên tục.

## 5. Quy định tiêu chí nghiệm thu ngay trong kế hoạch

“Đã giao file” không đồng nghĩa “đã sẵn sàng sử dụng”. Nhóm dữ liệu và bên nhận nên đồng ý trước về **điều kiện hoàn thành**.

### Bốn lớp nghiệm thu

**(1) Chất lượng dữ liệu**

- Nguồn, mốc trích xuất, thời gian và bộ lọc được ghi lại.
- Có kiểm tra số bản ghi, giá trị thiếu, trùng lặp và so khớp KPI với nguồn nghiệp vụ.
- Đã chỉ ra phần dữ liệu không được bao phủ và ảnh hưởng có thể có đến kết luận.

**(2) Tính hợp lệ phân tích**

- Phương pháp khớp câu hỏi mô tả, dự báo hoặc nhân quả.
- Có cỡ mẫu, đơn vị đo, các giả định quan trọng và phân tích độ bất định khi thích hợp.
- Kết quả có thể tái lập từ dữ liệu/phiên bản và mã tương ứng; không dùng dữ liệu tương lai trong đánh giá dự báo.

**(3) Khả năng hiểu và ra quyết định**

- Người nhận hiểu đúng ý nghĩa và giới hạn kết quả.
- Khuyến nghị gắn với phương án có thể thực hiện, chi phí và rủi ro.
- Có thể trả lời tình huống: “Nếu số liệu nằm ngoài ngưỡng này, ta làm gì?”

**(4) Khả năng vận hành**

- Đúng người có quyền truy cập tài liệu và nguồn số liệu cần dùng.
- Có đầu mối xử lý lỗi, lịch cập nhật, thời hạn dùng kết quả và điều kiện cần phân tích lại.
- Quyền truy cập dữ liệu cá nhân/nhạy cảm phù hợp với vai trò và chính sách nội bộ; báo cáo dùng số liệu tổng hợp khi đã đủ cho quyết định.

Một bảng nghiệm thu gọn có thể ghi nhận:

| Mục | Cách xác minh | Người xác nhận |
|---|---|---|
| KPI và phạm vi đúng | Đối chiếu với nguồn dữ liệu và định nghĩa đã thống nhất | Data analyst + chủ KPI |
| Kết luận có bằng chứng | Reviewer đọc phương pháp, kiểm tra giới hạn và độ bất định | Data reviewer |
| Dễ hiểu và dùng được | Người nhận thử đưa ra một quyết định từ tài liệu | Người ra quyết định |
| Có cơ chế triển khai/đo lường | Chỉ rõ owner, hệ thống ghi nhận và kế hoạch đánh giá | Product/Operations owner |
| Quyền truy cập phù hợp | Mở tài liệu bằng tài khoản người nhận được phép | Owner tài liệu/hệ thống |

Nếu thiếu một điều kiện quan trọng, ghi **chưa chấp nhận**, lý do, người xử lý và mốc cập nhật. Tránh ép báo cáo thành “đã hoàn thành” chỉ để đáp ứng thời hạn khi số liệu chưa đủ tin cậy.

## 6. Thống nhất trách nhiệm: ai làm, ai quyết định, ai đo?

Để kết quả không mắc kẹt giữa các nhóm, cần quy định người chịu trách nhiệm cuối cùng cho mỗi công việc. Một cách làm là bảng phân công giản lược:

| Hoạt động | Người thực hiện chính | Người chấp nhận/quyết định | Bên tham gia |
|---|---|---|---|
| Chốt câu hỏi, KPI và phạm vi | Analyst + product | Product owner | Vận hành, kỹ thuật |
| Chuẩn bị dữ liệu và phân tích | Analyst | Data lead/reviewer | Data engineering |
| Duyệt gói bàn giao | Analyst | Product owner | Data reviewer |
| Chọn hành động hoặc thử nghiệm | Product | Product owner | Analyst, vận hành |
| Triển khai tính năng/chính sách | Kỹ thuật hoặc vận hành | Chủ sở hữu quy trình | Product, analyst |
| Theo dõi chất lượng và đánh giá tác động | Analyst + product | Product owner | Kỹ thuật, vận hành |
| Quyết định tiếp tục, điều chỉnh hay dừng | Product | Product owner | Các bên có liên quan |

Vai trò thực tế có thể khác tùy tổ chức; điều quan trọng là mỗi đầu việc có **một đầu mối nhận trách nhiệm rõ ràng** và có đường phản hồi khi phát hiện sai số liệu hoặc tác dụng phụ.

### Nhật ký quyết định (decision log)

Nên ghi **mã quyết định**, thời điểm, vấn đề, tài liệu bằng chứng/phiên bản, phương án đã chọn, lý do, người phê duyệt, tình trạng triển khai và ngày đánh giá lại.

Ví dụ minh họa:

| Trường | Giá trị |
|---|---|
| Mã | DEC-001 |
| Quyết định | Thử gợi ý ngày thuê thay thế cho người dùng gặp lịch không khả dụng |
| Bằng chứng đầu vào | Decision brief phiên bản 1.0, dữ liệu quan sát bốn tuần |
| Giới hạn đã chấp nhận | Chưa biết tác động nhân quả; cần thử nghiệm |
| Hành động | Chuẩn bị A/B theo người dùng đủ điều kiện |
| Người quyết định | Product owner |
| Điều kiện đánh giá lại | Khi thử nghiệm có dữ liệu đủ theo kế hoạch phân tích đã chốt |

Nhật ký này có ý nghĩa hơn chỉ số “số lượt tải báo cáo”: nó cho phép kiểm tra xem bằng chứng đã được dùng ở đâu, quyết định nào phát sinh và phần việc nào chưa triển khai.

## 7. Đo việc sử dụng kết quả: chọn mẫu số đúng

Có thể theo dõi ba tầng chỉ số trung gian, nhưng mỗi tầng trả lời một câu hỏi khác nhau:

| Tầng | Chỉ số gợi ý | Định nghĩa và lưu ý |
|---|---|---|
| **Tiếp nhận** | Tỷ lệ báo cáo được nghiệm thu đúng thời hạn | Số báo cáo được người nhận chấp nhận đúng hạn / số báo cáo đến hạn |
| **Sử dụng** | Tỷ lệ quyết định có viện dẫn kết quả | Số quyết định thuộc phạm vi có ghi tài liệu/bằng chứng được dùng / tổng số quyết định thuộc phạm vi |
| **Thực thi** | Tỷ lệ hành động đã triển khai | Số hành động đã triển khai / số hành động đã được phê duyệt |
| **Kết quả** | Chuyển đổi, thời gian xử lý, doanh thu, hủy đơn, chi phí | Phải xác định đơn vị và cách đo tác động, không chỉ quan sát chênh lệch |

**Không dùng số lượt xem dashboard làm đại diện duy nhất cho mức sử dụng.** Một người có thể mở nhiều lần mà không có quyết định nào; một quyết định lớn có thể chỉ cần một lần xem. Nếu cần theo dõi lượt xem, nên đặt nó ở tầng *tiếp cận*, với phạm vi quyền truy cập và người dùng duy nhất rõ ràng.

### Ví dụ đo sự tiếp nhận và thực thi

Giả sử trong tháng có **12 quyết định đủ điều kiện** cần xem xét báo cáo phân tích; **9 quyết định** có ghi nhận đã sử dụng bằng chứng; trong số đó **6 hành động** được phê duyệt, và **4 hành động** đã triển khai. Đây là các con số **minh họa**.

- **Tỷ lệ quyết định có sử dụng bằng chứng:** \(9/12=75\%\).
- **Tỷ lệ hành động đã triển khai trong số đã phê duyệt:** \(4/6\approx66{,}7\%\).
- Không gọi \(4/12\) là “tỷ lệ triển khai” nếu chưa định nghĩa rõ mẫu số: 12 là số quyết định, trong khi 4 là số hành động, hai đơn vị có thể không tương ứng một-một.
- Không suy ra rằng 75% quyết định “tốt hơn” hoặc 66,7% hành động “có hiệu quả”. Đó là các chỉ số của **quy trình sử dụng**, chưa phải thước đo chất lượng hay tác động.

Để số liệu có thể đối chiếu, nhật ký quyết định nên có mã, ngày, phiên bản báo cáo đã tham khảo, hành động đã phê duyệt, trạng thái và người sở hữu. Quy tắc đếm phải chốt trước khi làm dashboard theo dõi.

## 8. Đánh giá tác động: khác với theo dõi KPI sau triển khai

Khi một khuyến nghị được triển khai, câu hỏi quan trọng thường là:

> **Nếu không triển khai hành động này, kết quả trong cùng điều kiện sẽ như thế nào?**

Đó là câu hỏi về **phản thực (counterfactual)**. Chỉ so sánh KPI trước/sau thường không đủ vì mùa vụ, ngân sách quảng cáo, giá, thành phần người dùng và thay đổi hệ thống khác có thể biến động đồng thời.

### 8.1. Chọn thiết kế đánh giá tương ứng

| Bối cảnh | Cách đánh giá | Có thể kết luận gì? |
|---|---|---|
| Có thể phân ngẫu nhiên và hạn chế ảnh hưởng chéo | **A/B theo người dùng/đơn vị phù hợp** | Ước lượng tác động của **việc được gán can thiệp** trên quần thể đủ điều kiện, nếu phép thử hợp lệ |
| Không phân ngẫu nhiên nhưng có nhóm đối chứng và lịch sử phù hợp | Difference-in-differences hoặc thiết kế bán thực nghiệm | Ước lượng tác động khi các giả định nhận dạng, như xu hướng song song, có cơ sở |
| Chỉ có chuỗi KPI trước/sau | So sánh xu hướng, mốc triển khai, phân khúc | Mô tả biến động và tạo giả thuyết; **chưa đủ chứng minh nhân quả** |
| Chỉ có đầu ra mô hình dự báo | Đánh giá sai số ngoài mẫu, hiệu chỉnh, drift | Biết mô hình dự báo tốt đến đâu; **không suy ra tác động của hành động dựa vào mô hình** |

Cần phân biệt **đánh giá mô hình dự báo** với **đánh giá quyết định nhờ mô hình**. AUC hoặc MAE tốt không cho biết có nên triển khai chiến dịch dựa trên mô hình hay không; cần đo phần giá trị tăng thêm, chi phí tiếp cận và tác dụng phụ của chiến dịch.

### 8.2. Ví dụ thử nghiệm tác động của gợi ý ngày thuê thay thế

Tiếp nối tình huống nền tảng đặt thuê, giả sử sản phẩm muốn thử một tính năng: khi khách chọn ngày không còn lịch trống, giao diện gợi ý ngày thay thế.

**Thiết kế giả định:**

- **Dân số:** người dùng đủ điều kiện vừa gặp ngày thuê không khả dụng; mỗi người chỉ vào thử nghiệm một lần.
- **Ngẫu nhiên hóa:** gán theo người dùng, 50% nhóm A (giao diện hiện tại), 50% nhóm B (có gợi ý ngày thay thế).
- **Chỉ số chính:** tỷ lệ người dùng được gán nhóm có ít nhất một đơn thuê hoàn tất trong **7 ngày** sau lần đủ điều kiện đầu tiên.
- **Chỉ số bảo vệ:** tỷ lệ hủy/hoàn tiền, lỗi đặt, số phiên hỗ trợ và sự hài lòng; định nghĩa cửa sổ đo thống nhất.
- **Cách phân tích:** giữ người dùng trong nhóm **đã được gán** khi phân tích (intention-to-treat); ghi riêng tỷ lệ thực sự thấy gợi ý để kiểm tra triển khai.

Kết quả **giả định để học tính toán**, không phải kết quả thử nghiệm thực tế:

| Chỉ số sau 7 ngày | Nhóm A | Nhóm B |
|---|---:|---:|
| Người dùng được gán nhóm | 4.000 | 4.000 |
| Người dùng có đặt thuê hoàn tất | 480 | 552 |
| Tỷ lệ hoàn tất | 12,0% | 13,8% |

Chênh lệch tỷ lệ là:

\[
13{,}8\%-12{,}0\%=+1{,}8\text{ điểm phần trăm}.
\]

So với nhóm A, mức tăng tương đối là \(1{,}8/12=15\%\). Trên quy mô **4.000 người dùng đủ điều kiện**, hiệu ứng điểm ước tính tương ứng khoảng **72 người dùng có ít nhất một đơn thuê tăng thêm**. Chỉ số này không cho biết chính xác số đơn tăng thêm nếu một người dùng có thể tạo nhiều đơn.

Nếu giả định đóng góp biên sau chi phí biến đổi tính trên **mỗi người dùng chuyển đổi tăng thêm** là **120.000 đồng**, thì đóng góp kỳ vọng được ước lượng ở mức \(72\times120.000=8.640.000\) đồng trên 4.000 người dùng. Nếu chi phí tăng thêm để cung cấp tính năng cho 4.000 người dùng là **2.400.000 đồng**, giá trị tăng thêm ước tính trước các chi phí khác là **6.240.000 đồng**. Tính toán này phụ thuộc các giả định về đóng góp biên của người dùng chuyển đổi tăng thêm, không có tác động lên doanh thu của những người dùng khác và chi phí được tính đủ; **không được suy diễn thành lợi nhuận thực tế chắc chắn**.

Với phép xấp xỉ chuẩn cho chênh lệch hai tỷ lệ độc lập, khoảng tin cậy 95% cho tác động tỷ lệ ở ví dụ này xấp xỉ **[+0,33; +3,27] điểm phần trăm**. Quy đổi theo 4.000 người dùng, mức tăng tương ứng từ khoảng **13 đến 131 người dùng** theo các điểm cuối xấp xỉ. Trừ chi phí giả định, khoảng giá trị tăng thêm minh họa có thể trải từ **âm** đến **dương**. Vì vậy, ngay cả khi bằng chứng nghiêng về tăng tỷ lệ đặt thuê, quyết định triển khai còn phụ thuộc độ bất định về hiệu quả tài chính, rủi ro hủy đơn, khả năng đáp ứng tồn kho và chi phí vận hành.

**Giới hạn cần kiểm tra:** phân ngẫu nhiên đúng cách; người dùng không bị tính hai nhóm; phiên bản app và event đầy đủ; số liệu người dùng đủ điều kiện cân bằng; việc nhóm B đặt thuê nhiều hơn có làm chiếm lịch trống của nhóm A (ảnh hưởng chéo) hay không; các chỉ số bảo vệ có xấu đi không. Nếu không bảo đảm các điều kiện cần thiết, phải hạ mức chắc chắn của kết luận.

### 8.3. Minh họa phép tính bằng Python

Đoạn mã tự chứa sau chỉ dùng thư viện chuẩn Python, tái tạo chênh lệch tỷ lệ, khoảng tin cậy xấp xỉ và giá trị tăng thêm **từ dữ liệu giả định**. Đoạn mã không thay thế cho kiểm định thiết kế thử nghiệm, làm sạch dữ liệu người dùng hay phân tích nhạy cảm.

~~~python
from math import sqrt

n_a, thanh_cong_a = 4_000, 480
n_b, thanh_cong_b = 4_000, 552
dong_gop_moi_nguoi_tang_them = 120_000  # dong
chi_phi_tang_them = 2_400_000     # dong cho 4.000 nguoi nhom B

p_a = thanh_cong_a / n_a
p_b = thanh_cong_b / n_b
chenh_lech = p_b - p_a

# Khoang tin cay 95% xap xi chuan (Wald), hai nhom doc lap.
se = sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
can_duoi = chenh_lech - 1.96 * se
can_tren = chenh_lech + 1.96 * se

so_nguoi_tang_them = chenh_lech * n_b
gia_tri_rong_uoc_tinh = (
    so_nguoi_tang_them * dong_gop_moi_nguoi_tang_them - chi_phi_tang_them
)

print(f"Tỷ lệ A: {p_a:.1%}; B: {p_b:.1%}")
print(f"Chênh lệch: {chenh_lech * 100:+.2f} điểm phần trăm")
print(f"CI 95% xấp xỉ: [{can_duoi * 100:+.2f}; "
      f"{can_tren * 100:+.2f}] điểm phần trăm")
print(f"Người dùng tăng thêm trên 4.000: {so_nguoi_tang_them:.0f}")
print(f"Giá trị ròng ước tính: {gia_tri_rong_uoc_tinh:,.0f} đồng")

# Tỷ lệ A: 12.0%; B: 13.8%
# Chênh lệch: +1.80 điểm phần trăm
# CI 95% xấp xỉ: [+0.33; +3.27] điểm phần trăm
# Người dùng tăng thêm trên 4.000: 72
# Giá trị ròng ước tính: 6,240,000 đồng
~~~

Khoảng tin cậy được tính trong ví dụ là **xấp xỉ theo mô hình lấy mẫu**, không có nghĩa 95% xác suất tác động thật nằm trong khoảng theo nghĩa hậu nghiệm. Trong thực tế cần chốt trước ngưỡng ra quyết định, cỡ mẫu, thời gian chạy, quy tắc dừng và cách xử lý nhiều chỉ số/so sánh; không nên tùy ý dừng thử nghiệm ngay khi thấy kết quả có vẻ thuận lợi.

## 9. Lập kế hoạch theo dõi tác động trước khi triển khai

Một kế hoạch đánh giá cần mô tả được **quá trình đo**, không chỉ nêu mục tiêu như “tăng chuyển đổi”.

| Thành phần | Câu hỏi phải chốt | Ví dụ |
|---|---|---|
| **Can thiệp** | Chính xác tính năng hoặc hành động nào thay đổi? | Hiển thị gợi ý ngày thay thế khi ngày chọn hết lịch |
| **Đơn vị áp dụng** | Người dùng, phiên, sản phẩm, cửa hàng hay khu vực? | Người dùng đủ điều kiện |
| **Đơn vị phân tích** | Tính kết quả trên đơn vị nào để tránh đếm trùng? | Một người dùng, thành công nếu có ≥1 đơn trong 7 ngày |
| **Đối chứng/phản thực** | So sánh với trạng thái nào và điều kiện nhận dạng là gì? | Nhóm ngẫu nhiên dùng giao diện cũ |
| **KPI chính** | Công thức, mẫu số, thời gian, nguồn sự kiện? | Người dùng đặt thuê trong 7 ngày / người dùng được gán |
| **Chỉ số bảo vệ** | Tác dụng phụ cần theo dõi? | Hủy đơn, hoàn tiền, lỗi đặt, khiếu nại |
| **Kiểm tra triển khai** | Có thực sự áp dụng đúng can thiệp không? | Log nhóm, log hiển thị, phân phối phiên bản |
| **Ngưỡng quyết định** | Khi nào mở rộng, điều chỉnh hoặc dừng? | Thỏa thuận trước theo hiệu quả, độ bất định, chi phí và bảo vệ |
| **Người và thời điểm đánh giá** | Ai tổng hợp, ai quyết định, khi nào kiểm lại? | Analyst phân tích; product owner quyết định sau cửa sổ đo |
| **Rủi ro diễn giải** | Có nhiễu, thiên lệch, ảnh hưởng chéo, thiếu dữ liệu? | Tồn kho hữu hạn có thể gây ảnh hưởng giữa hai nhóm |

### 9.1. Đường cơ sở và cách so sánh

Ghi rõ kỳ và mức tham chiếu **trước khi biết kết quả**. Với thử nghiệm ngẫu nhiên, nhóm đối chứng tạo tham chiếu chính; chuỗi lịch sử vẫn hữu ích để hiểu mùa vụ và thiết kế công suất, nhưng không nên thay nhóm đối chứng bằng một kỳ cũ khi đã có đối chứng hợp lệ.

Nếu chỉ có dữ liệu quan sát, nên viết minh bạch: “Sau triển khai, KPI tăng X” thay vì “Can thiệp làm KPI tăng X”. Muốn ước lượng nhân quả từ dữ liệu quan sát, phải xây dựng thiết kế phù hợp, kiểm tra các giả định và báo cáo mức độ bất định.

### 9.2. Đo hiệu quả tổng thể, không chỉ KPI thuận lợi

Một quyết định có thể giúp tăng số đơn nhưng làm tăng hủy, chi phí xử lý hoặc giảm trải nghiệm khách. Cần xem:

\[
\text{Giá trị tăng thêm ước tính}
=
\text{Lợi ích tăng thêm}
-
\text{Chi phí tăng thêm}
-
\text{Thiệt hại tăng thêm}.
\]

Khi chưa đo được các thành phần tài chính, không nên quy đổi tùy tiện sang một con số ROI chính xác. Có thể báo cáo riêng hiệu quả về KPI, chi phí, chỉ số bảo vệ và phạm vi chưa lượng hóa.

### 9.3. Khi nào cần đánh giá lại?

Quy định trước các sự kiện buộc mở lại phân tích: thay đổi định nghĩa KPI, hệ thống tracking thay event, sản phẩm đổi luồng, mô hình dự báo giảm hiệu suất ngoài mẫu, doanh nghiệp mở phân khúc mới hoặc lợi ích đã đo không lặp lại trong vận hành. Bản ghi phiên bản và chủ sở hữu giúp biết nên sửa kết quả cũ hay tạo phân tích mới.

## 10. Quy trình bàn giao và vòng phản hồi

Một quy trình khả thi có thể chạy theo sáu bước sau; thời điểm cụ thể phụ thuộc dự án:

1. **Trước khi làm:** ký nhận câu hỏi kinh doanh, KPI, người quyết định, thời hạn, gói đầu ra, thước đo sử dụng và cách đánh giá tác động.
2. **Khi phân tích:** kiểm tra dữ liệu và trao đổi các điểm bất thường sớm; cập nhật phạm vi có ghi nhận khi câu hỏi thực tế thay đổi.
3. **Trước bàn giao:** reviewer đối chiếu số liệu, phương pháp, phiên bản và ranh giới kết luận; người dùng thử đọc tóm tắt.
4. **Khi bàn giao:** trình bày quyết định được hỗ trợ, mức độ chắc chắn và các lựa chọn; xác nhận người nhận hiểu, có truy cập và chấp nhận tài liệu.
5. **Sau bàn giao:** ghi quyết định vào log, chuyển hành động đã phê duyệt cho owner, lưu lý do sử dụng hoặc không sử dụng khuyến nghị.
6. **Sau triển khai:** theo dõi việc áp dụng và chất lượng, đánh giá tác động theo kế hoạch, ra quyết định duy trì/sửa/dừng, cập nhật kiến thức vào phiên bản tiếp theo.

~~~mermaid
flowchart TD
    A["Chốt quyết định và tiêu chí bàn giao"] --> B["Phân tích, đối soát và review"]
    B --> C{"Người nhận nghiệm thu?"}
    C -- "Chưa" --> D["Ghi lỗi, owner, hạn sửa"]
    D --> B
    C -- "Có" --> E["Ghi quyết định và chủ hành động"]
    E --> F["Triển khai / thử nghiệm"]
    F --> G["Đo sử dụng, tác động và chỉ số bảo vệ"]
    G --> H{"Có đạt điều kiện đã thống nhất?"}
    H -- "Có" --> I["Duy trì / mở rộng có giám sát"]
    H -- "Chưa / chưa rõ" --> J["Điều chỉnh, thử lại hoặc dừng"]
    I --> K["Lưu bài học và phiên bản"]
    J --> K
~~~

### Mẫu ghi nhận một lần bàn giao

| Mục | Nội dung mẫu |
|---|---|
| Tài liệu và phiên bản | Phân tích hành trình đặt thuê, v1.0 |
| Câu hỏi đã trả lời | Tập trung điểm rơi ở bước chọn ngày thuê |
| Kết luận được phép sử dụng | Mô tả hiện tượng và phân khúc liên quan; chưa xác định tác động nhân quả |
| Những phần chưa chắc chắn | Tracking các phiên bản cũ, yếu tố mùa vụ, mức sẵn hàng |
| Người tiếp nhận | Product owner |
| Trạng thái nghiệm thu | Chấp nhận có điều kiện: bổ sung đối soát phiên bản app cũ |
| Quyết định | Chuẩn bị thử nghiệm gợi ý ngày thay thế |
| Người chịu trách nhiệm thực thi | Nhóm sản phẩm/kỹ thuật |
| Cách biết có ích | So sánh A/B, theo dõi booking 7 ngày và chỉ số bảo vệ |
| Mốc đánh giá lại | Sau khi hoàn tất cửa sổ thử nghiệm đã thỏa thuận |

Khi có thay đổi từ bản v1.0 sang v1.1, cần ghi **đã thay gì và vì sao**: dữ liệu, công thức KPI, phân khúc, giả định hay nội dung khuyến nghị. Không âm thầm cập nhật bảng dữ liệu trong tài liệu cũ nếu quyết định đã dựa trên phiên bản đó.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Bàn giao chỉ một file notebook | Người quyết định không có thông điệp hành động và giới hạn kết luận | Có tóm tắt một trang, khuyến nghị, độ bất định và phương án |
| Chỉ đếm lượt mở dashboard | Nhầm tiếp cận với sử dụng trong quyết định | Ghi quyết định tham khảo kết quả và hành động đi kèm |
| Không chốt mẫu số và cửa sổ đo | KPI thay đổi tùy người diễn giải | Thống nhất từ điển chỉ số và phạm vi trước khi đo |
| Người phân tích tự quyết hành động kinh doanh | Thiếu quyền quyết định và trách nhiệm triển khai | Xác định product/operations owner và quyết định được phê duyệt |
| Không có người duy trì dashboard | KPI lỗi hoặc hết hạn nhưng vẫn được sử dụng | Ghi owner, lịch làm mới, cảnh báo và điều kiện dừng dùng |
| Coi tăng KPI sau triển khai là tác động chắc chắn | Không có đối chứng để loại trừ yếu tố khác | Dùng A/B hoặc thiết kế nhân quả phù hợp; nếu không, ghi rõ là quan sát |
| Đo lợi ích nhưng bỏ qua chi phí, hủy đơn, lỗi sản phẩm | Khuyến nghị có thể gây thiệt hại ròng | Chốt chỉ số bảo vệ và phép tính chi phí–lợi ích |
| Báo cáo p-value mà không nêu cỡ tác động | Dễ đưa quyết định không đáng về mặt kinh tế | Báo cáo kích thước hiệu ứng, khoảng bất định và ngưỡng giá trị |
| Không ghi quyết định bị từ chối | Không học được lý do phân tích không được dùng | Lưu lý do: thiếu dữ liệu, không khả thi, trái ưu tiên hoặc rủi ro |
| Tái sử dụng kết quả ở quần thể khác | Khuyến nghị mất hiệu lực khi bối cảnh đổi | Xác định phạm vi áp dụng và điều kiện cần đánh giá lại |

## 12. Bài tập vận dụng

### Đề bài

Một nhóm dữ liệu của nền tảng đặt thuê đã bàn giao báo cáo mô tả về tỷ lệ khách rời khỏi hành trình khi lịch thuê không khả dụng. Trong tháng tiếp theo, có **10 quyết định sản phẩm thuộc phạm vi dùng báo cáo**, **8 quyết định ghi nhận đã tham khảo báo cáo**, từ đó **5 hành động được phê duyệt** và **3 hành động đã triển khai**. Các số liệu **giả định**, không phải dữ liệu thực tế.

Nhóm sản phẩm dự kiến thử tính năng gợi ý ngày thuê thay thế; có thể ngẫu nhiên hóa theo người dùng. Hãy trả lời:

1. Viết **năm trường tối thiểu** cần thống nhất trước khi coi báo cáo đã bàn giao thành công.
2. Tính **tỷ lệ quyết định có tham khảo báo cáo** và **tỷ lệ hành động triển khai trên hành động đã phê duyệt**. Hai chỉ số có chứng minh tác động lên đặt thuê không?
3. Viết một kế hoạch đánh giá tác động ngắn cho tính năng gợi ý ngày: đơn vị phân nhóm, nhóm đối chứng, KPI chính, cửa sổ theo dõi và hai chỉ số bảo vệ.
4. Nếu KPI đặt thuê tăng sau ngày triển khai nhưng không có nhóm đối chứng, nhóm nên trình bày kết luận thế nào?
5. Nêu một tình huống khiến kết quả phân tích đã bàn giao cần được xem xét lại.

### Tự đối chiếu

1. Có thể chọn: quyết định và người quyết định; định nghĩa KPI/phạm vi; sản phẩm và thời hạn bàn giao; tiêu chí nghiệm thu; người/địa điểm sử dụng; người triển khai; cách đo tác động và chỉ số bảo vệ. Năm trường bất kỳ phải đủ rõ để người nhận xác nhận và sử dụng.
2. Tỷ lệ sử dụng là \(8/10=80\%\). Tỷ lệ thực thi trên hành động phê duyệt là \(3/5=60\%\). Cả hai chỉ đo việc sử dụng/triển khai, **không chứng minh** tăng tỷ lệ đặt thuê.
3. Gán ngẫu nhiên người dùng đủ điều kiện vào giao diện hiện tại và giao diện gợi ý; theo dõi tỷ lệ người dùng có đơn thuê hoàn tất trong 7 ngày kể từ lần đủ điều kiện; bảo vệ có thể gồm hủy đơn và lỗi đặt. Phân tích theo nhóm được gán, kiểm tra tracking và ảnh hưởng chéo.
4. Ghi “tỷ lệ đặt thuê sau triển khai tăng so với trước” với số liệu, kỳ so sánh và giới hạn; không khẳng định tính năng **gây ra** toàn bộ mức tăng.
5. Ví dụ: ứng dụng đổi định nghĩa event đặt thuê, phát hiện mẫu số bị thiếu người dùng trên phiên bản cũ, đổi chính sách hủy hoặc sản phẩm mở sang khu vực có hành vi khác; cần rà soát phạm vi và phát hành bản cập nhật được kiểm chứng.

## 13. Checklist dùng khi chốt kế hoạch phân tích

- [ ] Người ra quyết định và **quyết định cần hỗ trợ** được xác định.
- [ ] Có câu hỏi phân tích, KPI, đơn vị, phạm vi, thời hạn và nguồn dữ liệu rõ ràng.
- [ ] Định dạng, kênh, quyền truy cập và **tiêu chí nghiệm thu** đã được thỏa thuận.
- [ ] Tài liệu nêu kết luận, bằng chứng, độ bất định, giả định và **giới hạn suy luận**.
- [ ] Có sản phẩm đủ để tái lập hoặc đối soát, phù hợp quyền truy cập và yêu cầu bảo mật dữ liệu.
- [ ] Có owner cho quyết định, triển khai, vận hành và đánh giá.
- [ ] Có cách ghi **quyết định đã sử dụng bằng chứng** và trạng thái hành động.
- [ ] Có thiết kế đánh giá tác động, đối chứng hoặc giải thích giới hạn nếu không có đối chứng.
- [ ] Có KPI chính, chỉ số bảo vệ, chi phí, thời gian và điều kiện tiếp tục/sửa/dừng.
- [ ] Có nhật ký phiên bản, cơ chế phản hồi và điều kiện phải đánh giá lại.

**Ghi nhớ:** thành công của phân tích không chỉ là trả lời đúng câu hỏi, mà còn là tạo ra **kết quả có thể tiếp nhận, sử dụng và kiểm tra hiệu quả**. Thống nhất bàn giao và đánh giá ngay từ kế hoạch giúp chuyển dữ liệu thành quyết định có trách nhiệm, đồng thời giúp cả nhóm học được điều gì thực sự tạo ra giá trị.
