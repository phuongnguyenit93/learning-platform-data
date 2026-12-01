# Xác định giả thuyết, chỉ báo chính và chỉ báo bảo vệ

## 1. Vì sao cần xác định giả thuyết trước khi thử nghiệm A/B?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học tìm hiểu cách phát hành Recreate, Rolling Update, Blue-Green và Canary, đồng thời thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Khi một phiên bản mới thay đổi hành vi sản phẩm, nhóm cần trả lời thêm một câu hỏi: **thay đổi đó có thực sự cải thiện kết quả mà người dùng hoặc doanh nghiệp quan tâm hay không?**

Thử nghiệm A/B giúp trả lời câu hỏi nhân quả bằng cách phân bổ các đơn vị đủ điều kiện vào hai nhóm:

- **Control (A):** tiếp tục dùng trải nghiệm hoặc hành vi hiện tại.
- **Treatment (B):** được tiếp xúc với thay đổi đang đánh giá.

Hai nhóm được phân bổ ngẫu nhiên theo một đơn vị đã xác định trước, rồi so sánh kết quả trong cùng khoảng thời gian. Nếu thiết kế đúng, khác biệt giữa hai nhóm có thể được quy cho thay đổi thử nghiệm trong phạm vi quần thể và điều kiện được định nghĩa.

Trước khi chia traffic, nhóm phải viết rõ giả thuyết, chọn một chỉ báo chính để đo kết quả và các chỉ báo bảo vệ để phát hiện tác dụng phụ. Nếu chỉ chọn metric sau khi đã xem dữ liệu, nhóm dễ vô tình chọn ra con số có vẻ tích cực mà không phản ánh mục tiêu ban đầu.

Sau bài học, người học có thể:

1. Chuyển một ý tưởng tính năng thành giả thuyết có thể kiểm chứng.
2. Viết giả thuyết không và giả thuyết đối, xác định hướng tác động mong đợi.
3. Chọn đơn vị randomization, đối tượng đủ điều kiện và thời điểm ghi nhận exposure.
4. Định nghĩa một primary metric với tử số, mẫu số, cửa sổ đo và nguồn dữ liệu rõ ràng.
5. Chọn guardrail metrics phản ánh độ tin cậy, hiệu năng, an toàn dữ liệu và kết quả nghiệp vụ.
6. Xác định MDE, cỡ mẫu, thời lượng và quy tắc dừng trước khi bắt đầu.
7. Phân biệt kết quả thống kê, ý nghĩa thực tiễn và điều kiện an toàn để phát hành.
8. Kết hợp A/B testing với Canary và progressive delivery mà không nhầm mục tiêu của chúng.

## 2. Từ ý tưởng sản phẩm tới giả thuyết có thể kiểm chứng

Một giả thuyết tốt mô tả thay đổi, nhóm chịu tác động, kết quả kỳ vọng và lý do có thể tạo ra kết quả đó. Tránh viết mục tiêu mơ hồ như “phiên bản mới tốt hơn” hoặc “trải nghiệm người dùng được cải thiện”.

Một cấu trúc hữu ích:

> Với **[đối tượng]**, khi chúng ta **[thay đổi cụ thể]**, thì **[chỉ báo kết quả]** sẽ **[tăng/giảm một mức có ý nghĩa]**, vì **[cơ chế hoặc lý do]**, trong **[cửa sổ đo]**.

Ví dụ cho dịch vụ catalog:

> Với người dùng đủ điều kiện đang tìm kiếm sản phẩm, khi trang kết quả hiển thị thứ tự sản phẩm được cá nhân hóa, tỷ lệ thêm sản phẩm vào giỏ trong cùng phiên sẽ tăng ít nhất 1 điểm phần trăm, vì kết quả phù hợp hơn với ý định tìm kiếm. Tỷ lệ lỗi tìm kiếm và p95 latency phải nằm trong giới hạn đã định.

Giả thuyết này cho biết:

- Đối tượng: người dùng đủ điều kiện đang tìm kiếm sản phẩm.
- Thay đổi: thuật toán xếp hạng cá nhân hóa.
- Kết quả chính: tỷ lệ thêm vào giỏ trong phiên tìm kiếm.
- Mức cải thiện tối thiểu: 1 điểm phần trăm tuyệt đối.
- Cơ chế kỳ vọng: kết quả phù hợp hơn với ý định.
- Điều kiện bảo vệ: lỗi tìm kiếm và latency không vượt ngưỡng.

### 2.1. Phân biệt điểm phần trăm và phần trăm thay đổi tương đối

Nếu tỷ lệ thêm vào giỏ tăng từ 10% lên 11%, mức tăng là:

- **1 điểm phần trăm (absolute lift):** 11% − 10% = 1 điểm phần trăm.
- **10% tăng tương đối (relative lift):** (11% − 10%) / 10% = 10%.

Hai cách diễn đạt khác nhau. Khi viết giả thuyết và MDE, phải ghi rõ đang nói về chênh lệch tuyệt đối hay tương đối.

### 2.2. Giả thuyết không và giả thuyết đối

Trong kiểm định thống kê, thường bắt đầu bằng hai giả thuyết:

- **H0 (null hypothesis):** không có khác biệt về primary metric giữa treatment và control trong quần thể được định nghĩa.
- **H1 (alternative hypothesis):** có khác biệt theo hướng hoặc phạm vi được kiểm tra.

Ví dụ với tỷ lệ chuyển đổi:

~~~text
H0: p_B - p_A = 0
H1: p_B - p_A != 0
~~~

Nếu câu hỏi chỉ quan tâm treatment có cải thiện metric hay không, có thể dùng kiểm định một phía khi hướng kiểm định được xác định trước và có lý do phù hợp. Không nên chọn kiểm định một phía sau khi đã nhìn thấy dữ liệu.

Đối với guardrail, câu hỏi thường là liệu treatment có làm xấu chỉ số vượt mức chấp nhận hay không. Có thể định nghĩa một biên không-thua-kém (non-inferiority margin) trước thử nghiệm. Ví dụ, p95 latency của treatment không được tăng quá 10% so với control. Cần chọn phương pháp kiểm định và khoảng tin cậy tương ứng; không kết luận “an toàn” chỉ vì khác biệt chưa đạt ý nghĩa thống kê.

## 3. Xác định mục tiêu, quần thể và đơn vị phân bổ

### 3.1. Xác định đối tượng đủ điều kiện

Trước khi chạy thử nghiệm, định nghĩa ai được tham gia và ai bị loại trừ. Các điều kiện có thể gồm:

- Người dùng có phiên đăng nhập hợp lệ.
- Khu vực hoặc thị trường đã hỗ trợ tính năng.
- Phiên bản ứng dụng hoặc thiết bị tương thích.
- Không thuộc nhóm nhân viên kiểm thử, bot hoặc traffic nội bộ.
- Không đang tham gia một thử nghiệm xung đột.
- Có đủ sự kiện đầu vào để đo primary metric.

Quần thể đủ điều kiện phải được xác định trước. Nếu treatment và control áp dụng tiêu chí lọc khác nhau, phép so sánh sẽ bị sai lệch.

### 3.2. Chọn đơn vị randomization

Đơn vị randomization là đối tượng được gán vào A hoặc B. Chọn sai đơn vị có thể gây nhiễm chéo (contamination) hoặc làm sai giả định độc lập của phân tích.

| Đơn vị | Khi phù hợp | Rủi ro cần xem xét |
|---|---|---|
| User/account | Trải nghiệm cá nhân cần nhất quán qua nhiều phiên | Một người có nhiều tài khoản hoặc đổi thiết bị |
| Tenant/organization | Người dùng trong cùng tổ chức chia sẻ dữ liệu/quy trình | Số tenant ít; các tenant khác quy mô |
| Session | Thử nghiệm hành vi trong một phiên độc lập | Cùng user có thể thấy cả A và B ở phiên khác |
| Request | Thử nghiệm kỹ thuật không lưu state giữa request | Một user có thể nhận cả hai biến thể; kết quả bị ảnh hưởng chéo |
| Cluster/region | Thử nghiệm thay đổi hạ tầng hoặc chính sách vùng | Số cluster ít, khác biệt vùng và tải |
| Time block | Thử nghiệm switchback khi không thể chia người dùng đồng thời | Seasonality và hiệu ứng tồn lưu qua block |

Với trải nghiệm người dùng, user/account thường là lựa chọn phù hợp vì cùng một người nên thấy một biến thể ổn định trong toàn bộ cửa sổ thử nghiệm. Với B2B, tenant có thể là đơn vị tốt hơn nếu các thành viên chia sẻ cấu hình, dữ liệu hoặc hành vi.

Không nên chọn request làm đơn vị chỉ vì gateway dễ chia 50/50. Nếu người dùng tạo giỏ hàng ở A rồi checkout ở B, kết quả có thể bị nhiễm chéo. Đơn vị phân bổ phải phù hợp với cách thay đổi tác động lên trạng thái và hành vi.

### 3.3. Assignment khác exposure

Cần phân biệt hai sự kiện:

- **Assignment:** hệ thống gán một đơn vị vào A hoặc B.
- **Exposure:** đơn vị đó thực sự được tiếp xúc với thay đổi.

Ví dụ, user được gán B khi đăng nhập nhưng không mở trang tìm kiếm. User đã được assign, nhưng chưa thực sự nhìn thấy kết quả cá nhân hóa. Primary analysis thường cần tuân theo nguyên tắc intention-to-treat (ITT): phân tích theo nhóm được gán ban đầu, kể cả khi một số đơn vị không thực sự sử dụng tính năng. Phân tích theo exposed users có thể hữu ích bổ sung, nhưng có thể bị selection bias vì hành vi tiếp xúc không ngẫu nhiên.

Ghi nhận cả assignment và exposure với timestamp, experiment ID, variant và đơn vị phân bổ. Không ghi thông tin nhạy cảm vào metric label.

### 3.4. Phân bổ phải ổn định và ngẫu nhiên

Một hệ thống assignment thường dùng hash ổn định từ experiment ID và user/tenant key để một đơn vị luôn nhận cùng variant trong thời gian thử nghiệm. Cần bảo đảm:

- Cùng đơn vị không đổi A/B qua các phiên hoặc thiết bị đã liên kết.
- Tỷ lệ phân bổ được cấu hình trước, ví dụ 50/50.
- Không có quy tắc routing vô tình ưu tiên một nhóm người dùng.
- Các thử nghiệm đồng thời không tạo tương tác không kiểm soát.
- Có thể tái tạo quyết định assignment từ metadata và phiên bản thuật toán.

Nếu dùng hash bucketing, thay salt hoặc cách chuẩn hóa key giữa thử nghiệm có thể làm người dùng đổi nhóm. Ghi lại phiên bản assignment logic và salt ID trong hồ sơ thử nghiệm, nhưng không công khai secret dùng để tạo hash.

## 4. Chọn primary metric

Primary metric là chỉ báo chính dùng để đánh giá giả thuyết. Mỗi thử nghiệm nên có một primary metric được xác định trước, cùng một định nghĩa có thể tính lại từ dữ liệu nguồn.

Một metric tốt cần:

1. Đo trực tiếp kết quả gắn với giả thuyết.
2. Có định nghĩa rõ ràng, nhất quán giữa A và B.
3. Có thể thu thập đủ tin cậy trong thời gian thử nghiệm.
4. Có độ nhạy phù hợp với mức thay đổi nhóm muốn phát hiện.
5. Không bị ảnh hưởng quá lớn bởi lỗi logging hoặc thay đổi instrumentation.
6. Có cửa sổ đo phù hợp với chu kỳ hành vi.

### 4.1. Các loại primary metric thường gặp

| Loại | Ví dụ | Khi phù hợp |
|---|---|---|
| Conversion rate | Người dùng thêm giỏ / người dùng đủ điều kiện đã thấy trang tìm kiếm | Thay đổi nhằm cải thiện hành vi hoàn tất |
| Revenue per user | Tổng doanh thu đủ điều kiện / số user được assign | Thay đổi ảnh hưởng tới giá trị kinh doanh |
| Task success rate | Tác vụ hoàn tất thành công / tổng tác vụ bắt đầu | Thay đổi luồng vận hành hoặc API |
| Time to complete | Thời gian từ bắt đầu đến hoàn tất tác vụ | Thay đổi nhằm giảm thời gian thao tác |
| Retention | User quay lại trong cửa sổ định nghĩa / user đủ điều kiện | Thay đổi nhằm cải thiện sử dụng dài hạn |
| Error-free session | Session không có lỗi thuộc định nghĩa / session đủ điều kiện | Thay đổi về độ ổn định trải nghiệm |

Không phải metric nào dễ đo cũng là metric tốt nhất. Ví dụ, số lần click có thể tăng vì giao diện gây nhầm lẫn và buộc người dùng click nhiều hơn. Cần chọn metric phản ánh outcome thay vì một hành động bề mặt.

### 4.2. Định nghĩa metric thành hợp đồng dữ liệu

Mỗi metric cần ghi rõ:

| Thuộc tính | Nội dung cần xác định |
|---|---|
| Tên | Tên duy nhất, dễ hiểu |
| Mục tiêu | Giả thuyết nào được đo |
| Tử số | Sự kiện hoặc đơn vị được tính là thành công |
| Mẫu số | Tập đơn vị đủ điều kiện |
| Đơn vị phân tích | User, tenant, session, request hay transaction |
| Cửa sổ đo | Trong phiên, 24 giờ, 7 ngày hoặc chu kỳ nghiệp vụ |
| Attribution | Kết quả được gán về assignment/exposure nào |
| Loại trừ | Bot, test account, duplicate event, dữ liệu lỗi |
| Nguồn | Event, bảng dữ liệu, log hoặc pipeline |
| Owner | Người chịu trách nhiệm metric |
| Guardrail dữ liệu | Cách phát hiện thiếu hoặc trùng event |

Ví dụ:

~~~text
Primary metric: Search-to-cart conversion
Numerator: Số user được assign có ít nhất một add_to_cart
            trong vòng 24 giờ sau lần search đủ điều kiện đầu tiên
Denominator: Số user đủ điều kiện được assign vào A hoặc B
Unit: User
Window: 24 giờ kể từ search đủ điều kiện đầu tiên
Analysis: Intention-to-treat
~~~

Cần quyết định trước cách xử lý user chưa có đủ 24 giờ quan sát ở cuối thử nghiệm. Có thể ngừng nhận thêm đơn vị mới và chờ cohort cuối hoàn tất cửa sổ attribution trước khi phân tích. Không nên so sánh user có đủ 24 giờ ở control với user mới được assign vài phút ở treatment.

### 4.3. Metric dạng tỷ lệ và metric dạng trung bình

Với tỷ lệ chuyển đổi, mỗi user thường được tính một lần theo kết quả có/không. Không được coi từng event click là một quan sát độc lập nếu nhiều click đến từ cùng user.

Với revenue per user, phân phối có thể lệch mạnh do một số ít giao dịch lớn. Cần chọn phương pháp phân tích phù hợp với phân phối và đơn vị randomization. Có thể dùng bootstrap ở cấp user/tenant hoặc phương pháp robust đã định trước. Không tùy tiện loại các giá trị cao sau khi xem kết quả.

Với latency, xác định percentile và tập request được đưa vào phân tích. p95 của candidate cần được tính theo cùng điều kiện request và cùng cửa sổ với control. So sánh hai nhóm có cơ cấu route khác nhau có thể tạo ra kết luận sai.

## 5. Chọn guardrail metrics để bảo vệ hệ thống và người dùng

Guardrail metric (chỉ báo bảo vệ) đo những tác động tiêu cực có thể xảy ra khi primary metric cải thiện. Một thay đổi có thể tăng conversion nhưng đồng thời làm latency cao hơn, tăng lỗi thanh toán, tạo nhiều đơn bị hủy hoặc gây quá tải database.

Guardrail không phải danh sách metric trang trí. Mỗi chỉ báo phải gắn với một rủi ro và một hành động cụ thể.

### 5.1. Nhóm guardrail kỹ thuật

| Nhóm rủi ro | Guardrail ví dụ | Hành động nếu vượt ngưỡng |
|---|---|---|
| Độ tin cậy | HTTP 5xx, gRPC error, timeout rate | Pause hoặc rút traffic candidate |
| Độ trễ | p95/p99 latency | Không mở rộng; kiểm tra dependency và saturation |
| Tài nguyên | CPU throttling, memory, OOM, file descriptors | Dừng tăng tải; kiểm tra capacity |
| Database | Query latency, connection pool saturation, deadlock | Giảm exposure và điều tra truy vấn |
| Queue | Consumer lag, retry, dead-letter rate | Giữ rollout; kiểm tra consumer và message |
| Tính đúng đắn | Duplicate transaction, invalid record, data loss | Abort ngay theo chính sách sự cố |
| Bảo mật | Authorization failure, access denied bất thường | Dừng exposure và điều tra quyền |
| Realtime | WebSocket abnormal close, gRPC stream reset | Pause; kiểm tra drain và timeout |

### 5.2. Nhóm guardrail nghiệp vụ

- Tỷ lệ thanh toán thất bại hoặc giao dịch bị đảo.
- Tỷ lệ đơn hàng bị hủy hoặc hoàn tiền.
- Tỷ lệ khiếu nại hoặc yêu cầu hỗ trợ.
- Tỷ lệ dữ liệu thiếu hoặc sai định dạng.
- Tỷ lệ người dùng bỏ dở luồng quan trọng.
- Tỷ lệ tác vụ xử lý trễ so với SLA.

Ví dụ, một thay đổi xếp hạng có thể tăng add-to-cart nhưng đồng thời làm tỷ lệ sản phẩm không còn hàng được thêm vào giỏ tăng cao. Primary metric tăng không đủ để kết luận release thành công nếu guardrail về tính hợp lệ của giỏ bị vi phạm.

### 5.3. Guardrail cứng và guardrail thống kê

Có thể chia guardrail thành hai nhóm:

- **Hard operational guardrail:** ngưỡng an toàn vận hành, ví dụ error rate vượt giới hạn SLO trong một khoảng thời gian, mất dữ liệu, lỗi phân quyền hoặc OOM hàng loạt. Vi phạm có thể kích hoạt abort ngay.
- **Statistical guardrail:** so sánh treatment và control để xác định mức suy giảm có thể chấp nhận, ví dụ p95 latency không tăng quá 10% hoặc conversion phụ không giảm quá 0,5 điểm phần trăm.

Với metric “càng thấp càng tốt”, cần định nghĩa rõ chiều tác động. Ví dụ, p95 latency tăng là xấu; tỷ lệ lỗi tăng là xấu. Với metric “càng cao càng tốt”, như task success rate, suy giảm là xấu.

### 5.4. Chọn biên bảo vệ trước thử nghiệm

Ví dụ chính sách:

~~~text
Primary:
  Search-to-cart conversion

Guardrails:
  p95 search latency: không tăng quá 10% so với control
  Search 5xx rate: không vượt 0.5%
  Invalid add-to-cart rate: không tăng quá 0.2 điểm phần trăm
  Database connection saturation: không vượt ngưỡng vận hành
~~~

Các con số trên chỉ minh họa. Ngưỡng production phải dựa trên SLO, baseline, tải và rủi ro nghiệp vụ. Không dùng một ngưỡng chung cho mọi dịch vụ.

Không nên kết luận guardrail “đạt” chỉ vì p-value lớn hơn 0,05. Có thể dữ liệu chưa đủ để phát hiện mức suy giảm. Nếu muốn chứng minh treatment không kém hơn control quá một biên, cần dùng thiết kế non-inferiority và khoảng tin cậy phù hợp.

## 6. Phân biệt guardrail, primary và diagnostic metrics

Ba loại metric phục vụ ba mục đích:

| Loại | Vai trò | Dùng để quyết định |
|---|---|---|
| Primary | Kiểm định giả thuyết chính | Treatment có tạo cải thiện mục tiêu không? |
| Guardrail | Bảo vệ giới hạn an toàn hoặc không-thua-kém | Có tác dụng phụ không thể chấp nhận không? |
| Diagnostic | Giải thích cơ chế và tìm nguyên nhân | Vì sao primary/guardrail thay đổi? |

Ví dụ cho tính năng tìm kiếm:

- Primary: tỷ lệ search-to-cart.
- Guardrail: search 5xx, p95 latency, invalid cart rate.
- Diagnostic: số sản phẩm hiển thị, tỷ lệ click vào top 3, số truy vấn không có kết quả, cache hit rate.

Diagnostic metrics giúp tìm nguyên nhân nhưng không nên biến thành primary metric sau khi đã xem kết quả. Nếu phát hiện một metric diagnostic quan trọng bất ngờ, hãy xem đó là giả thuyết mới và kiểm chứng trong thử nghiệm tiếp theo hoặc phân tích được điều chỉnh phù hợp.

## 7. Xác định MDE, cỡ mẫu và thời lượng thử nghiệm

### 7.1. Minimum Detectable Effect (MDE)

MDE là mức tác động nhỏ nhất mà thiết kế thử nghiệm có khả năng phát hiện với xác suất đã chọn. MDE không phải là mức cải thiện thực tế được bảo đảm.

MDE cần cân bằng:

- Giá trị kinh doanh của mức thay đổi.
- Lưu lượng và số đơn vị đủ điều kiện.
- Độ biến thiên của metric.
- Mức ý nghĩa thống kê (alpha).
- Statistical power (1 − beta).
- Thời gian thử nghiệm có thể chấp nhận.

Nếu đặt MDE quá nhỏ, thử nghiệm cần rất nhiều mẫu và có thể kéo dài. Nếu đặt quá lớn, thử nghiệm có thể bỏ lỡ một cải thiện nhỏ nhưng có giá trị.

### 7.2. Alpha, power và khoảng tin cậy

- **Alpha:** xác suất chấp nhận rủi ro dương tính giả theo thiết kế kiểm định, thường chọn 0,05 cho một primary metric trong ví dụ cơ bản.
- **Power:** xác suất phát hiện tác động ở mức MDE nếu tác động đó thực sự tồn tại; thường thiết kế ở mức 80% hoặc 90%.
- **Beta:** xác suất bỏ lỡ tác động ở mức MDE, bằng 1 − power.
- **Confidence interval:** khoảng giá trị tương thích với dữ liệu và phương pháp phân tích ở mức tin cậy đã chọn.

Ý nghĩa thống kê không đồng nghĩa với ý nghĩa kinh doanh. Một cải thiện rất nhỏ có thể có p-value thấp khi cỡ mẫu lớn nhưng không đáng chi phí triển khai. Ngược lại, một ước lượng có lợi nhưng khoảng tin cậy rộng có thể chưa đủ bằng chứng để phát hành rộng.

### 7.3. Ví dụ ước lượng cỡ mẫu cho conversion rate

Giả sử:

- Conversion hiện tại của control là 10%.
- Nhóm muốn phát hiện mức tăng tuyệt đối từ 10% lên 11%.
- MDE là 1 điểm phần trăm.
- Alpha hai phía là 0,05.
- Power là 80%.
- Phân bổ 50/50, quan sát độc lập ở cấp user, không có clustering và không điều chỉnh nhiều phép kiểm định.

Công thức xấp xỉ cho cỡ mẫu mỗi nhóm khi so sánh hai tỷ lệ:

~~~text
n ≈ 2 × (z_(1-alpha/2) + z_(1-beta))^2
     × p_bar × (1 - p_bar) / delta^2

p_bar ≈ (p_A + p_B) / 2
delta = p_B - p_A
~~~

Với p_A = 0,10, p_B = 0,11, p_bar = 0,105, delta = 0,01, z gần đúng là 1,96 và 0,84:

~~~text
n ≈ 2 × (1.96 + 0.84)^2 × 0.105 × 0.895 / 0.01^2
  ≈ 14,700 user mỗi nhóm
~~~

Cần khoảng 14.700 user đủ điều kiện ở mỗi nhóm, tổng gần 29.400 user, theo các giả định đơn giản trên. Đây là ước lượng lập kế hoạch, không thay thế công cụ tính cỡ mẫu hoặc phân tích statistician. Nếu randomization theo tenant/cluster, cần điều chỉnh cho tương quan trong cluster và số cluster. Nếu tỷ lệ phân bổ khác 50/50, số mẫu cần thiết thường tăng.

### 7.4. Thời lượng không chỉ là cỡ mẫu chia cho traffic

Thời gian thử nghiệm còn phụ thuộc:

- Chu kỳ ngày trong tuần và mùa vụ.
- Thời gian từ exposure đến outcome.
- Chu kỳ thanh toán, hoàn hàng hoặc gia hạn.
- Độ trễ ingestion và xử lý dữ liệu.
- Các ngày lễ, chiến dịch marketing hoặc sự kiện đặc biệt.
- Thời gian cần để các cohort hoàn tất cửa sổ attribution.

Nếu người dùng có hành vi khác nhau giữa ngày thường và cuối tuần, cần bao phủ đủ chu kỳ phù hợp. Không kết thúc thử nghiệm ngay khi vừa đạt cỡ mẫu nếu dữ liệu vẫn đang chờ hoàn tất attribution hoặc chỉ mới quan sát một phần chu kỳ.

## 8. Tránh các lỗi thống kê và sai lệch dữ liệu

### 8.1. Sample Ratio Mismatch (SRM)

Nếu cấu hình là 50/50 nhưng dữ liệu assignment cho thấy 60/40, cần điều tra trước khi đọc kết quả. Đây gọi là sample ratio mismatch (SRM).

Nguyên nhân có thể:

- Assignment không ổn định hoặc hash key bị thay đổi.
- Một nhóm bị loại khỏi pipeline logging nhiều hơn.
- Event exposure chỉ được ghi ở một variant.
- Điều kiện eligibility khác nhau giữa A và B.
- Cache, retry hoặc client version làm mất sự kiện.
- Một nhóm có lỗi khiến user không đi tới bước ghi exposure.

SRM là tín hiệu cảnh báo về randomization hoặc dữ liệu. Không nên chỉ điều chỉnh số liệu để ép hai nhóm cân bằng. Cần xác định nguyên nhân, đánh giá phạm vi ảnh hưởng và có thể phải dừng hoặc chạy lại thử nghiệm.

### 8.2. Peeking và dừng thử nghiệm tùy tiện

Nếu kiểm tra p-value nhiều lần rồi dừng ngay khi thấy kết quả có ý nghĩa, xác suất dương tính giả có thể cao hơn alpha đã đặt. Đây là vấn đề peeking/optional stopping.

Cách xử lý:

- Đặt cỡ mẫu và thời lượng trước.
- Chỉ đọc kết quả chính thức ở mốc đã định.
- Nếu cần giám sát liên tục để bảo vệ hệ thống, dùng hard operational guardrails riêng.
- Nếu muốn ra quyết định thống kê tuần tự, dùng phương pháp sequential testing hoặc alpha-spending đã thiết kế trước.
- Không dùng dashboard theo dõi hằng ngày để tự ý tuyên bố winner.

Việc dừng khẩn cấp do mất dữ liệu, lỗi bảo mật hoặc vi phạm SLO là quyết định vận hành, không phải kết luận thống kê về giả thuyết sản phẩm.

### 8.3. Multiple comparisons và metric fishing

Nếu thử nghiệm có nhiều primary metrics, nhiều phân đoạn và nhiều cách tính rồi chỉ báo cáo kết quả đẹp nhất, rủi ro phát hiện dương tính giả tăng lên.

Để giảm rủi ro:

- Chọn một primary metric chính.
- Đăng ký trước các secondary và guardrail metrics.
- Xác định trước phân đoạn quan trọng.
- Điều chỉnh multiple testing khi có nhiều giả thuyết xác nhận.
- Ghi lại mọi phân tích khám phá và đánh dấu rõ là exploratory.

### 8.4. Contamination và interference

Một người dùng có thể nhìn thấy cả A và B do nhiều thiết bị, nhiều tài khoản hoặc routing không ổn định. Một tenant có thể chia sẻ dữ liệu hoặc tác động tới tenant khác. Một nhóm treatment có thể làm tăng tải database chung và ảnh hưởng cả control.

Đây là những dạng nhiễm chéo hoặc interference. Cần chọn đơn vị randomization phù hợp, giữ assignment ổn định và theo dõi tác động ở dependency dùng chung. Trong một số trường hợp, phải randomize theo tenant, region hoặc time block thay vì user.

### 8.5. Novelty và seasonality

Người dùng có thể phản ứng mạnh trong vài ngày đầu vì tính mới lạ, sau đó hành vi trở lại bình thường. Lưu lượng cũng biến động theo ngày, giờ, chiến dịch và sự kiện. Cần chọn cửa sổ đo đủ dài để phân biệt hiệu ứng thực với novelty hoặc seasonality.

Không nên chạy treatment vào một tuần có chiến dịch lớn còn control chỉ có dữ liệu tuần bình thường nếu không có thiết kế kiểm soát phù hợp.

## 9. Kết hợp A/B testing với Canary và Progressive Delivery

Canary và A/B testing có thể dùng cùng một cơ chế routing nhưng trả lời hai câu hỏi khác nhau.

| Khía cạnh | Canary / progressive delivery | A/B testing |
|---|---|---|
| Mục tiêu | Giảm rủi ro phát hành và phát hiện regression | Ước lượng tác động nhân quả của thay đổi |
| Phân bổ | Có thể theo request, Pod, region hoặc cohort | Randomize theo đơn vị phù hợp với giả thuyết |
| Chỉ số chính | Error, latency, saturation, health | Primary outcome và guardrail |
| Quyết định | Tiếp tục, pause, abort, rollback | Có đủ bằng chứng về hiệu quả và an toàn không? |
| Thời lượng | Theo cửa sổ vận hành và đủ mẫu tín hiệu | Theo cỡ mẫu, power và cửa sổ outcome |
| Kết luận | Bản phát hành có ổn định để mở rộng không? | Thay đổi có cải thiện outcome trong quần thể nghiên cứu không? |

Một quy trình kết hợp có thể là:

1. Deploy candidate trong môi trường staging và chạy smoke test.
2. Canary nhỏ để xác nhận không có lỗi kỹ thuật nghiêm trọng.
3. Sau khi đạt guardrail vận hành, randomize user/tenant vào A/B.
4. Giữ stable và treatment đủ lâu để thu thập primary outcome.
5. Dừng nhận đơn vị mới và chờ attribution window hoàn tất.
6. Phân tích primary, guardrail và chất lượng dữ liệu.
7. Nếu kết quả đạt cả điều kiện sản phẩm và vận hành, mở rộng rollout.
8. Nếu có lỗi kỹ thuật, rollback ngay theo runbook; không đợi đủ mẫu thống kê.

Không nên dùng tỷ lệ 50/50 theo request để thay thế randomization theo user khi outcome được đo ở cấp user. Một người dùng thấy cả hai phiên bản sẽ làm hỏng tính nhất quán của treatment.

## 10. Ví dụ thiết kế một thử nghiệm A/B

### 10.1. Bối cảnh

Nhóm catalog muốn thử nghiệm thuật toán xếp hạng cá nhân hóa trên trang kết quả tìm kiếm. Phiên bản hiện tại là A; phiên bản mới là B.

### 10.2. Giả thuyết

> Với user đủ điều kiện có đăng nhập, thuật toán xếp hạng cá nhân hóa sẽ tăng search-to-cart conversion ít nhất 1 điểm phần trăm trong vòng 24 giờ sau search đủ điều kiện đầu tiên, vì kết quả phù hợp hơn với sở thích và hành vi gần đây.

H0: chênh lệch conversion B − A bằng 0.

H1: chênh lệch conversion B − A khác 0 theo kiểm định hai phía; quyết định phát hành yêu cầu ước lượng tác động đạt mức cải thiện thực tiễn đã định và guardrail không bị vi phạm.

### 10.3. Thiết kế

| Thành phần | Quyết định |
|---|---|
| Population | User đăng nhập, thị trường được hỗ trợ, có search event hợp lệ |
| Exclusion | Bot, nhân viên test, tài khoản nội bộ và user đang ở thử nghiệm xung đột |
| Randomization unit | User ID ổn định |
| Allocation | 50% A, 50% B |
| Assignment persistence | Giữ variant cho user trong suốt experiment |
| Exposure | Khi trang kết quả tìm kiếm hiển thị theo variant |
| Primary metric | Search-to-cart conversion trong 24 giờ |
| Guardrails | Search 5xx, p95 latency, invalid cart rate, database saturation |
| Diagnostics | Click-through top 3, zero-result rate, cache hit |
| MDE | +1 điểm phần trăm tuyệt đối |
| Alpha / Power | 0,05 hai phía / 80% |
| Stopping rule | Đủ cỡ mẫu, attribution window hoàn tất và ít nhất một chu kỳ tuần phù hợp |
| Operational abort | Vi phạm hard guardrail hoặc sự cố dữ liệu/bảo mật |

### 10.4. Ví dụ dữ liệu minh họa

Giả sử sau khi hoàn tất cửa sổ đo và kiểm tra SRM, có kết quả:

| Metric | A: Control | B: Treatment | Diễn giải |
|---|---:|---:|---|
| User được assign | 15.000 | 15.000 | Phân bổ đúng 50/50 |
| Search-to-cart conversion | 10,0% | 11,1% | B cao hơn 1,1 điểm phần trăm |
| Search 5xx rate | 0,12% | 0,13% | Chênh lệch nhỏ, trong ngưỡng vận hành |
| p95 search latency | 220 ms | 232 ms | Tăng khoảng 5,5%, dưới biên 10% giả định |
| Invalid cart rate | 0,10% | 0,11% | Cần đối chiếu khoảng tin cậy và biên guardrail |

Các con số này chỉ minh họa cách trình bày, không phải kết quả của hệ thống thực. Chưa thể kết luận winner chỉ từ bảng tỷ lệ. Cần tính khoảng tin cậy, kiểm tra phương pháp phân tích, sample size, phân phối traffic, SRM và các điều kiện đã đăng ký trước.

Nếu primary metric đạt ý nghĩa thống kê và mức cải thiện thực tiễn, đồng thời guardrail được chứng minh nằm trong biên chấp nhận, nhóm có thể đề xuất promote. Nếu khoảng tin cậy còn quá rộng hoặc guardrail chưa đủ dữ liệu, giữ trạng thái pause và thu thập thêm theo kế hoạch.

## 11. Quy tắc ra quyết định trước khi bắt đầu

Một quyết định phát hành nên dựa trên nhiều điều kiện cùng lúc:

~~~text
PROMOTE khi:
  - Primary metric đạt tiêu chí đã đăng ký
  - Khoảng tin cậy và effect size đáp ứng yêu cầu
  - Guardrail không vượt biên suy giảm
  - Không có SRM hoặc lỗi dữ liệu chưa giải thích
  - Đủ sample size và attribution window
  - Operational health vẫn đạt

PAUSE khi:
  - Chưa đủ mẫu hoặc chưa hết attribution window
  - Telemetry thiếu hoặc SRM chưa được giải thích
  - Kết quả không rõ và cần điều tra
  - Guardrail thống kê chưa đủ độ chính xác

ABORT / ROLLBACK khi:
  - Hard operational guardrail vi phạm
  - Lỗi bảo mật, mất dữ liệu hoặc sai lệch giao dịch
  - Candidate gây lỗi nghiêm trọng hoặc quá tải
  - Có bằng chứng rõ ràng về tác động gây hại
~~~

Một primary metric tăng không tự động cho phép phát hành. Nếu latency tăng vượt SLO hoặc tỷ lệ lỗi bảo mật tăng, cần dừng theo guardrail. Ngược lại, nếu không có ý nghĩa thống kê, không có nghĩa hai phiên bản chắc chắn tương đương; có thể thử nghiệm chưa đủ power.

### 11.1. Ý nghĩa thống kê và ý nghĩa thực tiễn

Cần xem đồng thời:

- Ước lượng effect size: treatment tốt hơn bao nhiêu?
- Khoảng tin cậy: phạm vi bất định rộng đến đâu?
- MDE và mức cải thiện có giá trị: hiệu quả có đủ lớn để bù chi phí?
- Guardrail: có tác dụng phụ nào vượt biên?
- Độ tin cậy dữ liệu: assignment, exposure và outcome có đầy đủ không?

Ví dụ, tăng conversion 0,1 điểm phần trăm có thể đạt ý nghĩa thống kê ở một hệ thống rất lớn nhưng không đủ bù chi phí vận hành. Một mức tăng 2 điểm phần trăm nhưng khoảng tin cậy rất rộng cũng chưa đủ cơ sở để kết luận chắc chắn.

## 12. Ghi nhận thử nghiệm và quản lý phiên bản

Mỗi thử nghiệm nên có một hồ sơ có thể tái lập:

| Trường | Nội dung |
|---|---|
| Experiment ID | Mã duy nhất |
| Owner | Người chịu trách nhiệm |
| Hypothesis | Giả thuyết đã đăng ký |
| Control/Treatment | Khác biệt giữa A và B |
| Artifact | Image digest hoặc release ID |
| Feature flag | Key, variant và cấu hình |
| Population | Điều kiện eligibility/exclusion |
| Randomization | Đơn vị, thuật toán và allocation |
| Metrics | Primary, guardrail, diagnostic |
| MDE/sample size | Mức tác động và số mẫu dự kiến |
| Analysis plan | Kiểm định, khoảng tin cậy, phân đoạn |
| Start/end criteria | Điều kiện bắt đầu, dừng, promote |
| Rollback | Quy trình và owner |
| Data compatibility | API, schema, session, event và message |

Ghi image digest để biết chính xác artifact nào phục vụ treatment. Nếu code hoặc cấu hình thay đổi giữa chừng, cần ghi nhận phiên bản mới; không gộp dữ liệu của nhiều treatment khác nhau dưới cùng một Experiment ID nếu thay đổi đó ảnh hưởng giả thuyết.

## 13. Bài thực hành: viết kế hoạch A/B trước khi chia traffic

### Mục tiêu

Thiết kế một thử nghiệm A/B cho tính năng xếp hạng tìm kiếm cá nhân hóa. Người học cần viết giả thuyết, định nghĩa primary metric, chọn guardrails, xác định đơn vị randomization và lập quy tắc quyết định trước khi triển khai.

### Nhiệm vụ

1. Mô tả vấn đề người dùng hoặc mục tiêu kinh doanh mà thay đổi muốn giải quyết.
2. Viết giả thuyết theo cấu trúc đối tượng, thay đổi, kết quả, mức tác động, lý do và cửa sổ đo.
3. Viết H0 và H1, xác định kiểm định một phía hay hai phía cùng lý do.
4. Định nghĩa population, eligibility và exclusion.
5. Chọn đơn vị randomization: user, tenant, session, request, cluster hoặc time block; giải thích vì sao.
6. Định nghĩa assignment event và exposure event; chỉ rõ trường hợp user được assign nhưng chưa exposure.
7. Chọn một primary metric và ghi tử số, mẫu số, đơn vị, cửa sổ attribution, nguồn dữ liệu.
8. Chọn ít nhất ba guardrail: một về độ tin cậy, một về hiệu năng/tài nguyên và một về kết quả nghiệp vụ hoặc tính đúng đắn.
9. Chọn diagnostic metrics để giúp giải thích kết quả.
10. Xác định MDE, alpha, power, cỡ mẫu và thời lượng dự kiến.
11. Đặt điều kiện promote, pause, abort và rollback.
12. Kiểm tra tương thích API, database, session, message khi A và B cùng hoạt động.
13. Viết kế hoạch phân tích và các phân đoạn được đăng ký trước.
14. Trình bày bằng chứng cần lưu trong Experiment ID/release record.

### Mẫu kế hoạch thử nghiệm

| Mục | Câu trả lời |
|---|---|
| Experiment ID / Owner |  |
| Vấn đề cần giải quyết |  |
| Giả thuyết |  |
| H0 / H1 |  |
| Population / Eligibility |  |
| Exclusion |  |
| Randomization unit |  |
| Allocation |  |
| Assignment / Exposure event |  |
| Primary metric |  |
| Numerator / Denominator |  |
| Attribution window |  |
| Guardrail 1 |  |
| Guardrail 2 |  |
| Guardrail 3 |  |
| Diagnostic metrics |  |
| MDE / Alpha / Power |  |
| Sample size / Duration |  |
| Promote criteria |  |
| Pause criteria |  |
| Abort / Rollback criteria |  |
| Compatibility plan |  |
| Analysis plan |  |

### Câu hỏi phân tích

- Vì sao primary metric phải được xác định trước khi xem kết quả?
- Nếu một user có nhiều session và thiết bị, đơn vị randomization nào phù hợp?
- Nếu user được assign B nhưng không nhìn thấy tính năng, nên xử lý trong ITT ra sao?
- Vì sao conversion tăng nhưng p95 latency vượt ngưỡng vẫn có thể phải rollback?
- Nếu tỷ lệ A/B quan sát là 60/40 dù cấu hình 50/50, cần làm gì trước khi phân tích?
- Khi nào cần randomize theo tenant hoặc cluster thay vì user?
- Tại sao không nên dừng thử nghiệm ngay khi p-value lần đầu xuống dưới 0,05?
- Nếu kết quả có ý nghĩa thống kê nhưng effect size nhỏ hơn giá trị kinh doanh tối thiểu, nên quyết định thế nào?

### Tiêu chí hoàn thành

- Giả thuyết có thể kiểm chứng và nêu rõ hướng tác động.
- Có một primary metric với định nghĩa tử số/mẫu số/cửa sổ đo.
- Guardrail gắn với rủi ro cụ thể và có ngưỡng/hành động.
- Đơn vị randomization và assignment/exposure được xác định.
- MDE, alpha, power, cỡ mẫu và thời lượng có lý do.
- Có kế hoạch phát hiện SRM, contamination và dữ liệu thiếu.
- Có quy tắc promote/pause/abort/rollback.
- Có kế hoạch tương thích dữ liệu và lưu metadata release.

## 14. Checklist trước khi mở thử nghiệm A/B

- [ ] Giả thuyết mô tả đối tượng, thay đổi, kết quả và cơ chế kỳ vọng.
- [ ] H0/H1 và hướng kiểm định được xác định trước.
- [ ] Population, eligibility và exclusion rõ ràng.
- [ ] Đơn vị randomization phù hợp với hành vi và trạng thái dùng chung.
- [ ] Assignment ổn định trong suốt thử nghiệm.
- [ ] Assignment event và exposure event được phân biệt.
- [ ] Có đúng một primary metric chính đã đăng ký.
- [ ] Primary metric có tử số, mẫu số, cửa sổ đo và nguồn dữ liệu.
- [ ] Guardrail kỹ thuật và nghiệp vụ phản ánh rủi ro chính.
- [ ] Biên không-thua-kém hoặc ngưỡng abort được xác định trước.
- [ ] MDE, alpha, power và cỡ mẫu được tính trước.
- [ ] Thời lượng bao phủ chu kỳ hành vi và attribution window.
- [ ] Có kiểm tra SRM, missing event, duplicate event và contamination.
- [ ] Có kế hoạch xử lý peeking và multiple comparisons.
- [ ] Stable và treatment tương thích API, database, session và message.
- [ ] Có release ID, image digest, experiment ID và owner.
- [ ] Có runbook pause, abort, rollback và tiêu chí phục hồi.

## 15. Tự đánh giá

Người học hoàn thành bài khi có thể chuyển một thay đổi sản phẩm thành giả thuyết kiểm chứng được, xác định một primary metric có hợp đồng dữ liệu rõ ràng và chọn guardrail bảo vệ người dùng cùng hệ thống. Người học cần giải thích được tại sao phải chọn đơn vị randomization phù hợp, vì sao assignment khác exposure, và tại sao không đủ cơ sở để promote khi chưa đủ mẫu hoặc guardrail chưa được chứng minh.

**Sai lầm cần tránh:** thay đổi primary metric sau khi xem dữ liệu; dùng request làm đơn vị cho outcome ở cấp user mà không kiểm soát nhiễm chéo; gọi một chỉ số không có ý nghĩa thống kê là bằng chứng hai nhóm tương đương; bỏ qua SRM; dừng thử nghiệm tùy tiện khi peeking; và cho rằng kết quả A/B tốt đồng nghĩa artifact đã an toàn về vận hành.

Kết quả cuối cùng là một kế hoạch A/B có giả thuyết, primary metric, guardrails, đơn vị phân bổ, MDE, cỡ mẫu, thời lượng và quy tắc quyết định. Kế hoạch đó cho phép nhóm đánh giá tác động sản phẩm bằng phương pháp có thể lặp lại, đồng thời giữ các giới hạn an toàn khi phát hành phiên bản mới.

