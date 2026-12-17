# Phân tích chất lượng, độ trễ và mức ổn định của nguồn

## 1. Vì sao phải đánh giá nguồn trước khi xây báo cáo BI?

Trong Business Intelligence (BI), một công thức tính đúng vẫn có thể tạo ra quyết định sai khi dữ liệu đầu vào thiếu giao dịch, trùng bản ghi hoặc cập nhật chậm. Ví dụ, dashboard báo doanh thu giảm 15% so với hôm qua; nguyên nhân có thể là nhu cầu mua hàng giảm, nhưng cũng có thể là cổng thanh toán chưa gửi đủ sự kiện. Nếu vội giảm ngân sách quảng cáo dựa trên dữ liệu chưa hoàn chỉnh, doanh nghiệp có thể phản ứng sai.

Khi xây hệ thống báo cáo phục vụ quyết định kinh doanh bằng **Excel, Power BI, Tableau hoặc Looker**, nên đánh giá nguồn dữ liệu theo ba trục riêng:

| Trục đánh giá | Câu hỏi cần trả lời | Ví dụ rủi ro |
|---|---|---|
| **Chất lượng (quality)** | Dữ liệu có đúng phạm vi, đầy đủ, hợp lệ, không ghi trùng và đối soát được không? | Doanh thu bị nhân đôi do một sự kiện thanh toán được gửi lại. |
| **Độ trễ (latency/timeliness)** | Mất bao lâu từ khi nghiệp vụ xảy ra đến khi số liệu sẵn sàng trên báo cáo? | Đơn đã thanh toán nhưng chỉ hiện trên dashboard sau 45 phút. |
| **Mức ổn định (reliability/stability)** | Nguồn có duy trì nhịp cập nhật, cấu trúc và tính khả dụng theo thời gian không? | Pipeline thường xuyên trễ giờ chốt hoặc lỗi khi nguồn đổi tên trường. |

Ba trục có liên hệ nhưng **không thay thế nhau**: một tệp được gửi đúng 08:00 hằng ngày vẫn có thể thiếu 20% dữ liệu; một nguồn đầy đủ sau 48 giờ có thể không đáp ứng báo cáo vận hành mỗi 15 phút; một nguồn đạt SLA hôm nay chưa chắc ổn định trong 30 ngày gần nhất.

**Kết quả học tập:** sau bài này, người học có thể lập hồ sơ nguồn, tính các chỉ số chất lượng và độ trễ, xem xét lịch sử vận hành, xác định ngưỡng cho phép theo mục đích báo cáo, và đưa trạng thái nguồn vào quy trình phát hành báo cáo.

## 2. Lập hồ sơ nguồn và hợp đồng dữ liệu

Trước khi chọn chỉ số giám sát, cần biết rõ dữ liệu là gì, do ai chịu trách nhiệm, được chuyển đến BI theo cơ chế nào và sử dụng cho quyết định nào.

| Thuộc tính cần ghi | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Nguồn và hệ thống sở hữu** | Ai phát sinh dữ liệu và ai xử lý sự cố? | Cổng thanh toán; đầu mối nhóm Payment. |
| **Đơn vị quan sát (grain)** | Một bản ghi là một đơn, một khoản thanh toán, một dòng hàng hay một lần thay đổi? | Một sự kiện thu tiền; nhiều sự kiện có thể thuộc cùng một đơn. |
| **Khóa định danh** | Dùng khóa nào chống gửi lại, nối bảng và đối soát? | payment_event_id, payment_id, order_id; mỗi khóa có vai trò khác nhau. |
| **Phạm vi nghiệp vụ** | Có bao gồm đơn hủy, giao dịch thử nghiệm, hoàn tiền, chi nhánh nào? | Chỉ khoản thanh toán thành công bằng VND, bỏ giao dịch thử. |
| **Mốc thời gian** | Giao dịch xảy ra lúc nào, nguồn tạo bản ghi khi nào, BI nhận lúc nào? | occurred_at_utc, source_updated_at_utc, ingested_at_utc. |
| **Chu kỳ/cơ chế chuyển dữ liệu** | API định kỳ, file, webhook, CDC hay streaming? | Webhook gần thời gian thực; có cơ chế gửi lại. |
| **Cấu trúc và quy tắc** | Những trường nào bắt buộc, kiểu dữ liệu, miền giá trị, phiên bản schema? | amount_vnd > 0 với sự kiện thu tiền; currency = VND. |
| **Thời hạn mong đợi** | Bao lâu dữ liệu phải tới và khi nào kỳ được coi là hoàn tất? | 95% sự kiện trong 15 phút; dữ liệu ngày chốt lúc 08:00 hôm sau. |
| **Bảo mật và quyền truy cập** | Có dữ liệu cá nhân, tài chính hay giới hạn chia sẻ không? | BI chỉ đọc trường cần thiết, phân quyền theo vai trò. |
| **Nguồn kiểm chứng** | Có nguồn độc lập nào dùng để đối soát? | Sổ giao dịch cổng thanh toán, báo cáo quyết toán hoặc sổ cái. |

**Hợp đồng dữ liệu (data contract)** là tập cam kết giữa nhóm cung cấp và nhóm sử dụng: định nghĩa trường, khóa và hạt dữ liệu, ý nghĩa trạng thái, múi giờ, lịch giao dữ liệu, giới hạn sai lệch, cách báo thay đổi và người phụ trách. Nó giúp phát hiện thay đổi trước khi công thức KPI hoặc mô hình dữ liệu bị ảnh hưởng.

Không nên dùng chung một cách chấm chất lượng cho mọi nguồn. Dữ liệu thanh toán dùng để đối soát có thể yêu cầu nghiêm ngặt hơn dữ liệu nhấp chuột dùng phân tích hành vi; dữ liệu khách hàng thay đổi hằng giờ có nhịp cập nhật khác bảng tỷ giá theo ngày. Mỗi nguồn phải gắn với **mục đích sử dụng, mức độ quan trọng và ngưỡng được phê duyệt**.

## 3. Phân tích chất lượng dữ liệu: định nghĩa và công thức

Nên tính chất lượng tại một **phạm vi rõ ràng**: nguồn, kỳ kinh doanh, trạng thái sự kiện, thời điểm quan sát (as-of) và quy tắc lọc. Nếu mẫu số thay đổi giữa các lần chạy, phải công bố phạm vi hoặc phiên bản để kết quả còn so sánh được.

### 3.1. Tính đầy đủ (completeness)

Có ít nhất hai khái niệm khác nhau:

1. **Đủ bản ghi (record coverage):** nguồn có gửi đủ đối tượng/sự kiện cần thiết hay không?
2. **Đủ thuộc tính (field completeness):** trong các bản ghi đã nhận, trường bắt buộc có giá trị hay không?

Khi có **số khóa kỳ vọng từ nguồn kiểm chứng độc lập**, có thể đo:

~~~text
Record coverage = Số khóa nghiệp vụ duy nhất đã nhận / Số khóa kỳ vọng trong phạm vi
Missing records = Số khóa kỳ vọng - Số khóa đã nhận (sau đối chiếu khóa)
Field completeness = Số bản ghi có trường bắt buộc / Số bản ghi cần kiểm tra
~~~

Chỉ lấy số hàng hôm nay chia cho số hàng hôm qua **không chứng minh** dữ liệu đã đủ, vì khối lượng giao dịch thực có thể tăng/giảm. Khi không có nguồn độc lập, có thể giám sát khối lượng theo lịch sử, số phân vùng đã đến và tín hiệu kết thúc đợt tải, nhưng phải ghi là **ước lượng/bất thường**, không gọi là tỷ lệ đầy đủ tuyệt đối.

### 3.2. Tính hợp lệ (validity)

Tỷ lệ hợp lệ phản ánh số bản ghi đáp ứng **toàn bộ quy tắc đã công bố** trên tổng bản ghi được kiểm tra:

~~~text
Validity rate = Số bản ghi đạt tất cả điều kiện / Số bản ghi được kiểm tra
Invalid rate = 1 - Validity rate
~~~

Các điều kiện thường gồm kiểu dữ liệu, giá trị được phép, quy tắc logic, mã ngoại tệ và thời điểm hợp lệ. Ví dụ, với sự kiện **thu tiền thành công**, amount_vnd phải là số dương, currency là VND và payment_status thuộc tập trạng thái được chấp nhận. Không nên áp quy tắc amount_vnd > 0 lên mọi bản ghi hoàn tiền nếu quy ước hoàn tiền lưu số âm: cần tách loại sự kiện và quy tắc tương ứng.

Nếu một bản ghi sai nhiều trường, chỉ tính **một lần** trong số bản ghi không hợp lệ; có thể ghi thêm số lỗi theo từng quy tắc để xác định nguyên nhân. Tỷ lệ hợp lệ cũng phải phân biệt với **độ chính xác (accuracy)**: dữ liệu đúng định dạng nhưng amount_vnd sai thực tế vẫn có thể qua kiểm tra hợp lệ.

### 3.3. Tính duy nhất, nhất quán, liên kết và chính xác

| Chiều chất lượng | Phép kiểm tra gợi ý | Lưu ý |
|---|---|---|
| **Uniqueness (duy nhất)** | Số hàng lặp theo khóa định nghĩa của **hạt dữ liệu** | Hai lần cập nhật của cùng một đơn có thể là phiên bản hợp lệ; không tùy tiện xóa theo order_id. |
| **Consistency (nhất quán)** | Giá trị và trạng thái khớp giữa nguồn, bảng tổng hợp, hệ thống liên quan | Chỉ đối chiếu sau khi đã thống nhất kỳ, múi giờ và định nghĩa. |
| **Referential integrity (toàn vẹn liên kết)** | Tỷ lệ khóa fact tìm được dimension tương ứng | Bản ghi đến trước bảng dimension có thể cần xử lý riêng, không tự xóa. |
| **Accuracy (chính xác)** | Số lượng và số tiền khớp với nguồn độc lập có thẩm quyền | Chênh lệch phải giải thích bằng hoàn tiền, thời gian ghi nhận, phạm vi và điều chỉnh. |
| **Conformity (đúng chuẩn)** | Mã quốc gia, tiền tệ, định dạng ngày, tên trạng thái thống nhất | Cần bảng ánh xạ có phiên bản và xử lý mã chưa biết. |

**Tỷ lệ hàng lặp** có thể được định nghĩa là số hàng dư sau phân nhóm khóa chia tổng số hàng có khóa hợp lệ. Với nhật ký sự kiện, khóa chống gửi lại thường là event_id. Với fact lưu trạng thái mới nhất theo khoản thanh toán, có thể dùng payment_id và quy tắc chọn phiên bản mới nhất. Hãy ghi rõ chọn **khóa nào, tại tầng dữ liệu nào**, vì cùng một bảng có thể có cả thay đổi hợp pháp lẫn bản sao ngoài ý muốn.

### 3.4. Chất lượng ở cấp phân nhóm

Một tỷ lệ toàn nguồn có thể che lấp vấn đề: 99% giao dịch đúng nhưng 30% đơn của một chi nhánh bị thiếu. Vì thế nên kiểm tra theo **kênh, cửa hàng, khu vực, phiên bản ứng dụng, trạng thái giao dịch, ngày nghiệp vụ và đợt nạp**. Cần chú ý cỡ mẫu: một phân khúc có hai giao dịch và một lỗi sẽ có tỷ lệ lỗi 50% nhưng chưa đủ để suy ra xu hướng; hiển thị cả tử số/mẫu số và quy định ngưỡng số lượng để cảnh báo hợp lý.

## 4. Đo độ trễ: từ sự kiện đến quyết định

Chỉ số thời gian phải được định nghĩa tại từng chặng; một dashboard “đã refresh” không có nghĩa dữ liệu mới nhất đã đến từ nguồn.

~~~mermaid
flowchart LR
    A["Nghiệp vụ phát sinh\noccurred_at"] --> B["Nguồn phát hành\nemitted_at"]
    B --> C["BI nhận\ningested_at"]
    C --> D["Bảng dùng cho báo cáo sẵn sàng\nmodeled_at"]
    D --> E["Semantic model / dataset refresh\nrefreshed_at"]
    E --> F["Dashboard cập nhật\npublished_at"]
~~~

Tất cả các mốc dùng để trừ thời gian nên là **instant UTC** hoặc kiểu timestamp có thông tin múi giờ được chuẩn hóa. Có thể phân rã:

~~~text
Source emission delay = emitted_at - occurred_at
Transport delay = ingested_at - emitted_at
Transformation delay = modeled_at - ingested_at
Reporting delay = published_at - modeled_at
End-to-end latency = published_at - occurred_at
~~~

Công thức các chặng chỉ cộng khớp nếu các mốc thuộc **cùng một sự kiện/phiên bản** và được đo theo cùng hệ đồng hồ. Không mặc nhiên gọi thời gian truy cập dashboard của người dùng là thời điểm dữ liệu sẵn sàng: có thể còn bộ nhớ đệm trình duyệt, lịch làm mới mô hình hoặc quyền truy cập khác nhau.

Các thước đo thường dùng:

- **P50, P95, P99 độ trễ:** các phân vị từ tập sự kiện được xác định rõ. P95 = 38 phút nghĩa là khoảng 95% sự kiện trong tập đo có độ trễ **không quá** 38 phút theo quy tắc phân vị đã chọn; số còn lại có thể trễ hơn.
- **Tỷ lệ đúng hạn:** số sự kiện có độ trễ không vượt ngưỡng, chia cho tất cả sự kiện đủ điều kiện đánh giá.
- **Time to completeness:** thời gian từ khi kỳ nghiệp vụ kết thúc đến khi nguồn đạt mức bao phủ yêu cầu (ví dụ 99,9%) và được xác nhận chốt.
- **Freshness (độ mới):** khoảng thời gian kể từ mốc dữ liệu hoặc lần đồng bộ thành công gần nhất theo định nghĩa. Không đồng nhất freshness với độ trễ từng giao dịch.
- **Late-arrival share:** tỷ lệ sự kiện có business_date thuộc kỳ cũ nhưng đến sau giờ chốt as-of đã công bố.

**Một cạm bẫy quan trọng:** không có đơn mua mới trong giờ qua có thể là tình huống kinh doanh bình thường. Nếu lấy NOW() trừ MAX(occurred_at) để báo nguồn ngừng hoạt động, bạn có thể gây báo động giả. Nên kết hợp tín hiệu heartbeat/tiến độ CDC, số bản ghi kỳ vọng, sự kiện kết thúc lô và lịch nguồn. Ngược lại, heartbeat đến đều chưa chứng minh rằng **bản ghi kinh doanh** không bị mất.

Khi timestamp từ hai hệ thống cho độ trễ âm, phải kiểm tra đồng hồ lệch, timezone, cách định nghĩa mốc và xử lý bản ghi bất thường; không ép độ trễ âm thành 0 rồi đưa vào thống kê như dữ liệu tốt. Với streaming, dùng **event time** để gán kỳ nghiệp vụ, **processing/ingestion time** để đo khả năng cập nhật, và quy tắc watermark hoặc đóng cửa sổ để chốt kết quả. Việc watermark tiến lên không tự động bảo đảm tất cả sự kiện muộn đã được nhận.

## 5. Đánh giá mức ổn định theo lịch vận hành

Độ ổn định nên được đánh giá **trong nhiều kỳ** và theo đúng cam kết nguồn, thay vì chỉ chụp tình trạng một lần tải thành công.

| Chỉ số ổn định | Cách tính/ghi nhận | Diễn giải đúng |
|---|---|---|
| **On-time delivery rate** | Số lần bàn giao đủ điều kiện trước hạn / Số lần phải bàn giao | Một lần đến muộn vẫn có thể thành công về kỹ thuật nhưng trượt giờ chốt. |
| **Scheduled run success rate** | Số lịch chạy thành công / Tổng lịch phải chạy | Cần quy tắc rõ về việc retry thành công có được tính đúng giờ hay không. |
| **Availability** | Thời gian dịch vụ/đầu ra đáp ứng điều kiện sẵn sàng / Thời gian phải phục vụ | Không nên suy availability chỉ từ số lần chạy, nhất là nguồn liên tục. |
| **Failure frequency và MTTR** | Số sự cố, thời gian sửa từ lúc phát hiện đến phục hồi theo chính sách | Ghi cả độ dài và ảnh hưởng nghiệp vụ, không chỉ số lỗi. |
| **Schema-change incidents** | Số thay đổi làm hỏng hợp đồng dữ liệu | Có thể gây lỗi âm thầm nếu trường mới bị bỏ qua hoặc kiểu bị ép. |
| **Volume/latency variability** | Độ dao động số bản ghi và độ trễ qua ngày/giờ | Cần so với ngày trong tuần, mùa vụ, chiến dịch và các kỳ đồng dạng. |
| **Recovery and replay success** | Khả năng nạp lại an toàn mà không mất/ghi đôi | Cần idempotency, kiểm soát checkpoint và dấu vết lịch sử. |

**Phân biệt on-time và eventually successful:** 30 lần tải được lên lịch, tất cả cuối cùng thành công sau khi retry, nhưng chỉ 27 lần đủ trước 08:00 thì **tỷ lệ hoàn tất sau khắc phục là 100%**, còn **tỷ lệ đúng giờ là 90%**. Đối với báo cáo ban giám đốc gửi lúc 08:30, tỷ lệ đúng giờ thường hữu ích hơn tỷ lệ hoàn tất cuối cùng.

Một nguồn API có uptime cao vẫn có thể gây sai số liệu nếu response không đầy đủ hoặc thay đổi phân trang. Theo dõi đồng thời số trang/khoảng thời gian đã đọc, tốc độ phân trang, mã lỗi, giới hạn request, tính lặp lại, việc hết hạn token và dấu kết thúc lô.

## 6. Tình huống định lượng: nguồn thanh toán của một dashboard doanh thu

Giả định công ty vận hành website tại Việt Nam; các sự kiện thu tiền thành công trong **ngày kinh doanh 01/06/2026** được xác định theo Asia/Ho_Chi_Minh, ngày đổi lúc 00:00. Đội BI xem dữ liệu lúc **08:00 ngày 02/06/2026** theo giờ Việt Nam. Nguồn kiểm chứng độc lập đã xác nhận có **1.000 payment_id khác nhau** trong phạm vi đó; mọi chỉ số của ví dụ chỉ tính đến mốc as-of này.

Tại BI landing, có **985 hàng** của kỳ này. Tất cả có payment_id; có **10 hàng gửi lặp** sau khi xác định đúng hạt một khoản thanh toán (các hàng lặp không phải phiên bản cập nhật hợp lệ), nên còn **975 payment_id duy nhất**. Trong 975 bản ghi duy nhất:

- 12 bản ghi thiếu currency bắt buộc.
- 7 bản ghi có số tiền không hợp lệ theo loại sự kiện thu tiền.
- 5 bản ghi có trạng thái không thuộc tập cho phép.
- Ba nhóm lỗi được giả định **không chồng lặp** trong ví dụ.
- Có 850/975 payment_id đến BI trong vòng **15 phút** từ khi sự kiện xảy ra; P95 độ trễ nhận dữ liệu là **38 phút**.
- Trong 30 lịch cập nhật trước đó, có 28 lịch chạy **thành công và đủ dữ liệu đúng giờ**.

### 6.1. Tính chỉ số tại as-of

| Chỉ số | Phép tính | Kết quả |
|---|---|---:|
| Số giao dịch duy nhất đã nhận | 985 − 10 | **975** |
| Record coverage | 975 / 1.000 | **97,50%** |
| Giao dịch còn thiếu so với nguồn chuẩn | 1.000 − 975 | **25** |
| Tỷ lệ hàng gửi lặp trên landing | 10 / 985 | **1,02%** |
| Bản ghi duy nhất đạt toàn bộ kiểm tra hợp lệ | 975 − 12 − 7 − 5 | **951** |
| Validity rate | 951 / 975 | **97,54%** |
| Usable coverage so với nguồn chuẩn | 951 / 1.000 | **95,10%** |
| Tỷ lệ giao dịch đến trong 15 phút | 850 / 975 | **87,18%** |
| P95 độ trễ nhận | Quan sát trên 975 payment_id | **38 phút** |
| Tỷ lệ lịch cập nhật thành công đúng hạn | 28 / 30 | **93,33%** |

**Usable coverage** kết hợp thiếu giao dịch và lỗi tính hợp lệ: số giao dịch dùng được chia cho số giao dịch kỳ vọng. Đây là chỉ số bổ sung rất hữu ích cho khả năng sử dụng báo cáo, nhưng không thay cho phân tích từng nguyên nhân. Không cộng tỷ lệ thiếu với tỷ lệ lỗi hợp lệ vì chúng có mẫu số khác nhau.

Giả sử đội nghiệp vụ đặt ngưỡng minh họa: record coverage ≥ 99%, validity ≥ 99%, tỷ lệ nhận trong 15 phút ≥ 95%, tỷ lệ cập nhật đúng hạn ≥ 99%. Cả bốn chỉ số trong ví dụ đều **dưới ngưỡng**, dù pipeline có thể hiển thị một lượt tải “thành công”. Quyết định phù hợp là đánh dấu báo cáo doanh thu **chưa đạt điều kiện phát hành chính thức**, điều tra 25 giao dịch thiếu, 24 bản ghi sai, tỷ lệ trễ và các lần tải lỡ hạn.

**Các ngưỡng này chỉ dùng để học cách đánh giá, không phải tiêu chuẩn chung**. Một báo cáo theo tuần có thể chấp nhận độ trễ khác bảng theo dõi gian lận thời gian gần thực. Hơn nữa, nếu payment_id chứa nhiều khoản thanh toán từng phần, cần đổi grain/phương pháp đếm; dữ liệu minh họa đã giả định một payment_id tương ứng một khoản thanh toán thuộc phạm vi.

### 6.2. Tách hiện tượng để tìm nguyên nhân

Không thể kết luận 25 giao dịch thiếu là lỗi cổng thanh toán. Có thể chúng chưa được gửi do khoảng thời gian đồng bộ bị bỏ sót, lỗi phân trang, bộ lọc nhầm trạng thái, hàng đợi chậm hoặc lỗi gán múi giờ. Nên lấy **danh sách ID chênh lệch** giữa nguồn độc lập và landing, rồi kiểm tra theo partition, kênh và mốc thời gian.

Tương tự, 24 bản ghi không hợp lệ có thể xuất phát từ thay đổi schema, trường nhập liệu ở upstream hoặc bản ghi chưa đủ trạng thái cuối cùng. Không sửa cứng hàng loạt trên dashboard. Hãy phân loại, ghi vết, liên hệ chủ nguồn và làm rõ có thể khắc phục tự động hay cần xác nhận nghiệp vụ.

## 7. Cài đặt kiểm tra có thể tái sử dụng trong SQL

Các ví dụ dùng cú pháp **PostgreSQL** và bảng minh họa payment_landing. Giả sử event_at_utc và ingested_at_utc là kiểu **timestamptz**, payment_id là khóa của một khoản thanh toán, source_event_id nhận diện sự kiện nguồn. Mọi điều kiện lọc ngày và as-of phải thống nhất với hợp đồng dữ liệu của ví dụ.

### 7.1. Khóa phạm vi và đếm trùng

~~~sql
WITH bounds AS (
    SELECT
        TIMESTAMP '2026-06-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS start_utc,
        TIMESTAMP '2026-06-02 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS end_utc,
        TIMESTAMP '2026-06-02 08:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS cutoff_utc
), scoped AS (
    SELECT p.*
    FROM payment_landing p
    CROSS JOIN bounds b
    WHERE p.event_at_utc >= b.start_utc
      AND p.event_at_utc < b.end_utc
      AND p.ingested_at_utc <= b.cutoff_utc
      AND p.event_type = 'payment_captured'
), counts AS (
    SELECT
        COUNT(*) AS raw_rows,
        COUNT(*) FILTER (WHERE payment_id IS NULL) AS null_id_rows,
        COUNT(DISTINCT payment_id) AS distinct_payment_ids
    FROM scoped
)
SELECT
    raw_rows,
    null_id_rows,
    distinct_payment_ids,
    raw_rows - null_id_rows - distinct_payment_ids AS repeated_rows
FROM counts;
~~~

Truy vấn trên đo **hàng dư theo payment_id**, sau khi tách bản ghi thiếu khóa. Chỉ dùng kết quả repeated_rows làm tỷ lệ gửi lặp nếu đã xác nhận cùng một payment_id trong phạm vi này **không thể chứa các sự kiện hợp lệ khác nhau**. Với nguồn CDC hoặc event log, phải xác định đúng event_id, phiên bản và quy tắc cập nhật; nếu không, truy vấn có thể phân loại nhầm các phiên bản hợp pháp là hàng trùng.

Để đo tính hợp lệ trên tập duy nhất, phải chọn bản ghi chuẩn theo quy tắc được đồng ý, chẳng hạn phiên bản mới nhất theo source_version; nếu chỉ có các bản sao hoàn toàn giống nhau, có thể chọn bản đến đầu tiên. Sau đó kiểm tra mỗi điều kiện trên **cùng tập 975 khoản thanh toán**.

### 7.2. Độ trễ nhận dữ liệu

Đo độ trễ từ sự kiện đến lần xuất hiện đầu tiên trong landing; trong ví dụ này giả định event_at_utc **không thay đổi giữa các bản gửi lại**.

~~~sql
WITH bounds AS (
    SELECT
        TIMESTAMP '2026-06-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS start_utc,
        TIMESTAMP '2026-06-02 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS end_utc,
        TIMESTAMP '2026-06-02 08:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS cutoff_utc
), first_seen AS (
    SELECT DISTINCT ON (p.payment_id)
        p.payment_id, p.event_at_utc, p.ingested_at_utc,
        EXTRACT(EPOCH FROM (p.ingested_at_utc - p.event_at_utc)) / 60.0
            AS latency_minutes
    FROM payment_landing p
    CROSS JOIN bounds b
    WHERE p.payment_id IS NOT NULL
      AND p.event_type = 'payment_captured'
      AND p.event_at_utc >= b.start_utc
      AND p.event_at_utc < b.end_utc
      AND p.ingested_at_utc <= b.cutoff_utc
    ORDER BY p.payment_id, p.ingested_at_utc, p.source_event_id
)
SELECT
    COUNT(*) AS payments_observed,
    COUNT(*) FILTER (WHERE latency_minutes < 0) AS clock_anomalies,
    COUNT(*) FILTER (
        WHERE latency_minutes >= 0 AND latency_minutes <= 15
    ) AS arrived_in_15m,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE latency_minutes >= 0 AND latency_minutes <= 15
        ) / NULLIF(COUNT(*), 0), 2
    ) AS pct_in_15m,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY latency_minutes
    ) FILTER (WHERE latency_minutes >= 0) AS p95_latency_minutes
FROM first_seen;
~~~

Truy vấn giữ các bản ghi có độ trễ âm trong **mẫu số SLA**, ghi riêng số bất thường và bỏ chúng khỏi phân vị; nhờ vậy không làm tỷ lệ đúng hạn đẹp lên bằng cách loại bỏ lỗi đồng hồ. Cần bổ sung kiểm tra **sự kiện chưa từng đến**: chúng không xuất hiện trong first_seen nên không ảnh hưởng phân vị trên tập quan sát, nhưng vẫn làm giảm record coverage so với nguồn chuẩn.

**Không dùng một truy vấn tự thân để tuyên bố đã đối soát đủ:** nguồn chuẩn 1.000 ID phải được lấy độc lập theo cùng business_date, trạng thái và as-of (nếu hai hệ thống có các thời điểm chốt khác nhau, cần giải thích chênh do thời gian). Nếu các bản ghi bị cập nhật hoặc xóa sau giờ chốt, cần snapshot hoặc lịch sử phiên bản để tái lập kết quả tại as-of.

## 8. Dùng kết quả để kiểm soát báo cáo Excel và các công cụ BI

Thiết kế một bảng **source_quality_snapshot** theo kỳ đo, ví dụ:

| Trường | Nội dung |
|---|---|
| source_id, dataset_id | Tên nguồn và tập dữ liệu được kiểm tra. |
| business_date, as_of_utc | Kỳ nghiệp vụ và thời điểm chốt phép đo. |
| expected_ids, observed_ids | Số khóa kỳ vọng từ nguồn chuẩn và số khóa đã nhận. |
| duplicate_rows, invalid_rows | Số hàng dư và số bản ghi không hợp lệ. |
| coverage_pct, validity_pct, usable_pct | Các tỷ lệ tính từ tử số/mẫu số đã công bố. |
| latency_p95_min, pct_within_sla | Phân vị trễ và tỷ lệ đúng hạn. |
| scheduled_runs, on_time_runs | Lịch tải phải chạy và số lần đạt điều kiện đúng hạn. |
| contract_version, status, owner | Phiên bản quy tắc, trạng thái được duyệt và người xử lý. |

**Không chỉ lưu mỗi phần trăm**. Lưu tử số, mẫu số, ngưỡng và phiên bản quy tắc giúp kiểm toán, tính tỷ lệ gộp đúng cách và giải thích biến động. Ví dụ, tỷ lệ đầy đủ toàn tháng phải tính từ tổng khóa đã nhận chia tổng khóa kỳ vọng theo các ngày **không chồng lặp**, không lấy trung bình đơn giản của 30 tỷ lệ ngày khi mỗi ngày có lượng giao dịch khác nhau.

Trong **Excel/Power Query**, nhập bảng snapshot đã chuẩn hóa, tạo cột trạng thái hoặc PivotTable theo ngày và nguồn, rồi giữ lại thông tin as-of khi xuất báo cáo. Trong **Power BI**, có thể dùng source_quality_snapshot làm fact giám sát, nối với bảng ngày, nguồn và owner; hiển thị biểu đồ xu hướng coverage, P95, số cảnh báo và lần báo cáo bị khóa. Trong **Tableau hoặc Looker**, xây cùng các measure từ tử số/mẫu số, quy tắc lọc trạng thái và kỳ chốt; không tự định nghĩa “tỷ lệ đầy đủ” khác nhau giữa dashboard.

Dashboard chất lượng nên có hai mức:

1. **Tổng quan cho người dùng báo cáo:** nguồn nào đang đáng tin, dữ liệu mới tới mốc nào, KPI nào bị ảnh hưởng, lần phát hành gần nhất đã được duyệt chưa.
2. **Chi tiết cho vận hành dữ liệu:** danh sách ID thiếu/trùng, lỗi từng quy tắc, độ trễ theo giờ/partition, các lần chạy thất bại, thay đổi schema, log xử lý và lịch sử điều chỉnh.

Một ô “Xanh” chỉ nên xuất hiện khi **đủ bằng chứng cho các điều kiện bắt buộc**, không phải vì thiếu dữ liệu giám sát nên không thấy lỗi. Nếu chưa có mẫu số độc lập để xác minh coverage, báo “chưa xác minh” thay vì tự cho là 100%.

### Quy tắc ra quyết định theo mức độ rủi ro

Có thể xây cơ chế **data-quality gate** cho từng loại báo cáo:

| Trạng thái đề xuất | Điều kiện điển hình | Hành động |
|---|---|---|
| **Sẵn sàng** | Tất cả điều kiện bắt buộc đạt ngưỡng; đã đối soát nguồn quan trọng | Cho phép phát hành theo lịch. |
| **Tạm tính / hạn chế sử dụng** | Có sai lệch nhỏ được nhận diện, KPI chỉ phục vụ tham khảo | Hiển thị rõ phạm vi ảnh hưởng, as-of và người chịu trách nhiệm; không dùng cho quyết định nhạy cảm. |
| **Chặn phát hành** | Thiếu giao dịch trọng yếu, sai số vượt ngưỡng hoặc nguồn chuẩn không thể xác minh | Giữ phiên bản công bố gần nhất, cảnh báo owner, điều tra và đối soát lại. |
| **Chưa có bằng chứng** | Kiểm tra không chạy, thiếu số chuẩn, lỗi pipeline giám sát | Không đánh đồng với trạng thái đạt; yêu cầu xử lý trước khi sử dụng làm số chính thức. |

Ngưỡng và quyền quyết định ai được phép phát hành phải dựa trên **mức độ quan trọng của KPI**, quy định nghiệp vụ và lịch phát hành. Việc dữ liệu bất thường có nên chặn báo cáo vận hành theo phút hay báo cáo tài chính đã chốt là quyết định được thống nhất trước với nhóm sở hữu nghiệp vụ.

## 9. Quy trình xử lý khi nguồn có dấu hiệu bất thường

Khi chỉ số chất lượng hoặc độ trễ vượt ngưỡng, có thể đi theo quy trình sau:

1. **Xác nhận tín hiệu:** kiểm tra lại phạm vi kỳ, timezone, as-of, cỡ mẫu, lịch nghỉ và thay đổi chiến dịch; xác định lỗi thật hay thay đổi nghiệp vụ.
2. **Khoanh vùng:** xác định nguồn, partition, chi nhánh, phiên bản API, trạng thái giao dịch, mốc thời gian bắt đầu và các bảng/dashboard bị ảnh hưởng bằng lineage.
3. **Đối soát bằng ID:** so khóa nguồn chuẩn với BI; phân tách thiếu, trùng, không hợp lệ và đến muộn. Với sự cố doanh thu, so thêm tổng số tiền và cơ chế hoàn/hủy.
4. **Xác định nguyên nhân kỹ thuật/nghiệp vụ:** lỗi kết nối, phân trang, CDC checkpoint, retry thiếu idempotency, thay đổi schema, lệch múi giờ, đồng hồ nguồn, điều kiện lọc hay cập nhật trạng thái.
5. **Khôi phục có kiểm soát:** nạp bù đúng phân vùng, khử gửi lặp, áp quy tắc version, chạy lại kiểm tra và đối soát; tránh chỉ sửa số thủ công trong dashboard.
6. **Công bố trạng thái:** ghi as-of mới, nguồn và KPI chịu tác động, số chênh đã khắc phục, owner và quyết định giữ bản cũ, phát hành phiên bản mới hay tiếp tục đánh dấu tạm tính.
7. **Ngăn lặp lại:** bổ sung kiểm tra hợp đồng dữ liệu, cảnh báo theo chu kỳ và kịch bản khôi phục, theo dõi kết quả qua nhiều đợt cập nhật.

Để cảnh báo không trở thành nhiễu, mỗi cảnh báo nên có **ngưỡng, khoảng đo, điều kiện miễn trừ có lý do, người nhận, mức độ ưu tiên, thời hạn xử lý và quy tắc tự đóng**. Cũng cần ghi lại bao nhiêu lần cảnh báo đúng/sai và mất bao lâu để phát hiện, khắc phục.

## 10. Bài tập tự thực hành

Một nguồn đơn hàng phục vụ báo cáo buổi sáng có **600 mã đơn duy nhất** trong bảng nguồn chuẩn cho ngày kinh doanh đã chốt. Đến giờ chốt của BI, landing có **590 hàng**, trong đó **8 hàng là bản gửi trùng** theo khóa đơn đã xác nhận; không có hàng thiếu khóa. Sau khi bỏ các bản gửi trùng, có **12 mã đơn** vi phạm ít nhất một quy tắc bắt buộc (được tính duy nhất một lần trong số mã lỗi). Có **510 mã đơn** đến BI trong vòng 20 phút kể từ khi nghiệp vụ xảy ra. Trong 14 lần cập nhật theo lịch, **13 lần thành công và đủ điều kiện trước hạn**.

**Yêu cầu:** (a) tính số đơn duy nhất đã nhận và số đơn thiếu; (b) tính record coverage, tỷ lệ hàng trùng, validity rate và usable coverage; (c) tính tỷ lệ đơn nhận trong 20 phút và tỷ lệ lịch cập nhật đạt hạn; (d) nếu ngưỡng cho coverage là 98%, validity 99%, nhận đúng hạn 95% và lịch cập nhật 98%, hãy nêu trạng thái nên công bố và hai kiểm tra tiếp theo.

### Đáp án tự đối chiếu

| Kết quả | Phép tính | Giá trị |
|---|---|---:|
| Đơn duy nhất đã nhận | 590 − 8 | **582 đơn** |
| Đơn thiếu | 600 − 582 | **18 đơn** |
| Record coverage | 582 / 600 | **97,00%** |
| Tỷ lệ hàng gửi trùng | 8 / 590 | **1,36%** |
| Số đơn hợp lệ | 582 − 12 | **570 đơn** |
| Validity rate | 570 / 582 | **97,94%** |
| Usable coverage | 570 / 600 | **95,00%** |
| Nhận trong 20 phút | 510 / 582 | **87,63%** |
| Lịch cập nhật đạt hạn | 13 / 14 | **92,86%** |

Cả bốn tiêu chí được giao ngưỡng đều **không đạt**. Trong một quy trình yêu cầu mọi điều kiện bắt buộc phải qua kiểm tra, báo cáo chưa đủ cơ sở để phát hành chính thức. Hai việc kiểm tra tiếp theo có thể là: đối chiếu **18 mã đơn thiếu** với log API/CDC và dữ liệu nguồn theo kỳ; rà **12 mã đơn lỗi**, các mốc ingested_at và những lịch tải trễ để xác định tác động đến KPI. Cần ghi kèm trạng thái dữ liệu và as-of; không kết luận số đơn thực tế giảm nếu chưa phân biệt thiếu dữ liệu với thay đổi kinh doanh.

## 11. Những nguyên tắc cần nhớ

Một nguồn đủ tốt cho BI phải được đánh giá ở **đúng hạt dữ liệu, đúng kỳ nghiệp vụ, đúng thời điểm as-of và đúng mục đích sử dụng**. Chất lượng cho biết bản ghi có dùng được và đối soát được không; độ trễ cho biết khi nào dữ liệu đến; mức ổn định cho biết quy trình cung cấp dữ liệu có giữ được cam kết qua thời gian không. Giữ lại tử số, mẫu số, trạng thái, phiên bản hợp đồng và lịch sử xử lý sẽ giúp hệ thống báo cáo trong Excel, Power BI, Tableau hoặc Looker hỗ trợ quyết định đáng tin cậy ngay cả khi nguồn phát sinh sự cố.
