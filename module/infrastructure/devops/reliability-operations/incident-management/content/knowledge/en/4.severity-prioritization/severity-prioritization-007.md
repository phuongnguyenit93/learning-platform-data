# Xác định tình trạng khẩn cấp khi chưa đủ dữ liệu

Trong những phút đầu của một sự cố dịch vụ, thông tin thường **chưa đầy đủ, đến trễ hoặc mâu thuẫn**. Dashboard có thể mất dữ liệu đúng ở khu vực gặp lỗi; khách hàng báo không thanh toán được trong khi HTTP 5xx vẫn thấp; một job đã ghi sai vài bản ghi nhưng chưa biết ảnh hưởng đến bao nhiêu người. Nếu chờ “đủ chứng cứ” mới tuyên bố khẩn cấp, tổ chức có thể bỏ lỡ cơ hội chặn thiệt hại. Ngược lại, nếu coi mọi tín hiệu chưa rõ là sự cố mức cao nhất, đội trực dễ huy động sai nguồn lực, gây mệt mỏi cảnh báo và thực hiện thay đổi vội vàng.

Bài học thuộc chương **Phân cấp và ưu tiên** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là thực hành **ra quyết định có trách nhiệm trong điều kiện thiếu thông tin**: phát hiện và khai báo sớm, phân cấp tác động tạm thời, ưu tiên kiểm tra và giảm thiểu, thiết lập Incident Command, truyền thông minh bạch, xác nhận khôi phục và cải tiến runbook qua postmortem không đổ lỗi.

> **Nguyên tắc cốt lõi:** Không có số liệu **không đồng nghĩa không có tác động**; nhưng một giả thuyết nghiêm trọng cũng **chưa phải hậu quả đã xảy ra**. Ghi riêng **điều quan sát được**, **điều suy luận có căn cứ**, **điều chưa biết** và **hành động cần thực hiện trước khi quá muộn**.

Thang `SEV1–SEV4` và `P0–P3` trong bài chỉ để minh họa cách phân cấp, không phải chuẩn bắt buộc. Ngưỡng khai báo incident, thẩm quyền quyết định, thời hạn phản hồi, cách xử lý dữ liệu và nghĩa vụ thông báo phải tuân theo chính sách của tổ chức.

## 1. Vì sao thông tin ban đầu không bao giờ hoàn hảo?

### 1.1. Nhiều lớp hệ thống quan sát cùng một sự cố ở những thời điểm khác nhau

Một hành trình người dùng có thể đi qua thiết bị, mạng, CDN, gateway, API, hàng đợi, cơ sở dữ liệu và bên thứ ba. Mỗi lớp có telemetry khác nhau:

| Tín hiệu | Điều có thể biết | Điều **không** nên suy ra |
|---|---|---|
| CPU hoặc số pod không khỏe | Thành phần kỹ thuật có bất thường | Mọi người dùng đều đã mất dịch vụ |
| HTTP 5xx tại API | Một nhóm request đã thất bại | Số người dùng duy nhất bị ảnh hưởng bằng số 5xx |
| Request rate giảm đột ngột | Có thể mất traffic hoặc mất đo lường | Không có request lỗi nghĩa là dịch vụ đã khỏe |
| Synthetic checkout thất bại | Một kịch bản tại một điểm đo không hoàn tất | Tất cả khách hàng đều không thanh toán được |
| Phản ánh từ khách hàng | Có dấu hiệu tác động đến trải nghiệm thật | Toàn bộ khu vực hoặc tenant đều lỗi |
| Audit thấy quyền truy cập thay đổi | Có khả năng thay đổi phạm vi tiếp cận dữ liệu | Chắc chắn đã có người ngoài tải dữ liệu |
| Đối soát phát hiện lệch số dư | Có vi phạm bất biến trên tập đã kiểm tra | Toàn bộ giao dịch đều sai hoặc chỉ những bản ghi đó sai |

Một thông tin có thể **đủ để khởi động ứng cứu** nhưng **chưa đủ để kết luận phạm vi cuối cùng**. Quy trình phải hỗ trợ cả hai việc: hành động đúng lúc và tiếp tục tìm bằng chứng.

### 1.2. Phân biệt bốn khái niệm

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Tín hiệu (signal)** | Hệ thống hoặc con người quan sát thấy điều gì? | Alert tăng timeout hoặc báo cáo một tenant không đăng nhập được |
| **Sự cố nghi ngờ (suspected incident)** | Có lý do đáng tin rằng hành trình/dữ liệu người dùng bị ảnh hưởng không? | Synthetic đăng nhập thất bại đồng thời một khách hàng phản ánh |
| **Tình trạng khẩn cấp (emergency)** | Có cần huy động hoặc khống chế ngay để tránh hậu quả nghiêm trọng không? | Job đang ghi đè dữ liệu không rõ có backup; quyền truy cập bí mật đang mở |
| **Severity (SEV)** | Mức tác động của incident nghiêm trọng đến đâu theo chính sách? | SEV2 **tạm thời**, cần xem lại khi xác nhận số người dùng bị ảnh hưởng |

Một incident **có thể cần hành động khẩn cấp dù severity chưa chắc chắn**. Tình trạng khẩn cấp là quyết định vận hành theo mức rủi ro và thời gian còn lại; severity mô tả mức tác động được đánh giá. Cũng có những incident nghiêm trọng trong quá khứ nhưng không còn cần hành động P0 sau khi đã ngăn nguồn gây hại.

### 1.3. Hai lỗi quyết định đối nghịch

**Đánh giá thấp vì thiếu bằng chứng:** Dashboard mất log tại khu vực xảy ra outage; không có dữ liệu mới nên người trực kết luận “0% lỗi”. Quyết định bỏ qua đã biến thiếu quan sát thành bằng chứng an toàn giả.

**Đánh giá quá cao vì nhầm dự báo với thực tế:** Một canary 0,5% traffic bị lỗi và sắp mở rộng. Nhóm ghi “100% người dùng đã mất dịch vụ” dù chưa rollout. Điều đúng là ghi **0,5% traffic đang ở canary, hậu quả thực còn đang đo**, kèm **nguy cơ lan rộng và yêu cầu dừng rollout khẩn**.

Cả hai lỗi được tránh bằng cách giữ **tác động đã quan sát** và **nguy cơ dự báo** ở hai trường khác nhau.

## 2. Tập thông tin tối thiểu để ra quyết định ban đầu

Không cần có nguyên nhân gốc mới được khai báo incident. Có thể bắt đầu với một “bản ghi tối thiểu” gồm:

1. **Dấu hiệu:** điều gì xảy ra, nguồn tín hiệu, thời điểm, ảnh chụp/correlation ID hoặc phản ánh có thể kiểm chứng.
2. **Hành trình/tài sản:** đăng nhập, checkout, đối soát, dữ liệu nguồn, phân quyền, thành phần an toàn; nếu chưa rõ ghi “đang xác định”.
3. **Hậu quả khả dĩ:** người dùng không làm được gì, kết quả có thể sai ở đâu, dữ liệu nào có nguy cơ mất/lộ.
4. **Phạm vi đã biết và chưa biết:** vùng, tenant, người dùng, giao dịch, hệ thống; không điền `0` cho trường chưa đo.
5. **Thời hạn quyết định:** điều gì sẽ tồi tệ hơn nếu chậm 5–15 phút, công việc tự chạy lại khi nào, hạn nghiệp vụ nào sắp tới.
6. **Người quyết định và hành động tiếp:** on-call/IC, người kiểm tra giả thuyết, biện pháp khống chế an toàn, thời điểm cập nhật tiếp theo.

Ví dụ nội bộ:

> “09:06 ICT: Synthetic checkout ở vùng Đông thất bại 3 lần liên tiếp; khách hàng A phản ánh không hoàn tất đơn. Dashboard tổng thể chưa ghi tăng 5xx nhưng telemetry vùng Đông trễ 8 phút. **Đã biết:** có ít nhất một hành trình thất bại và một khoảng trống quan sát. **Chưa biết:** số người dùng/tenant, có thu tiền trùng hay không. **Tiếp theo:** IC xác nhận incident tạm thời; on-call chạy kiểm tra end-to-end độc lập, chủ thanh toán đối soát đơn, mốc xét lại 09:11.”

Từ đây đội trực đã có thể hành động, không cần chờ một bảng thống kê hoàn chỉnh.

### 2.1. Ghi ba lớp bằng chứng

| Lớp | Nên ghi | Ví dụ câu diễn đạt |
|---|---|---|
| **Đã quan sát/xác nhận** | Kết quả đo trực tiếp hoặc chứng cứ đáng tin với nguồn/thời điểm | “Synthetic checkout thất bại ở 2 điểm đo vùng Đông lúc 09:06” |
| **Giả thuyết có căn cứ** | Mô hình liên hệ tín hiệu với hậu quả, chỉ rõ tiền đề chưa xác minh | “Có thể lỗi cổng thanh toán; cần trace và đối soát” |
| **Chưa biết/không đủ quan sát** | Mẫu số, nhóm chưa đo, giới hạn log, điều kiện cần kiểm tra | “Chưa biết các giao dịch đã bị thu tiền hay chỉ timeout ở client” |

Một giả thuyết phải có **phép kiểm tra giúp bác bỏ hoặc xác nhận**, không chỉ có người tin nó. “Tất cả khách hàng đang lỗi” không được đưa vào lớp đã xác nhận khi chỉ có một mẫu synthetic.

### 2.2. Dùng số liệu đúng đơn vị, không tạo độ chính xác giả

Nên tách:

- **Request-level:** số 5xx, timeout, queue depth, event lỗi.
- **Journey-level:** số lượt thử người dùng đủ điều kiện đã thất bại, vượt thời hạn hoặc nhận kết quả sai.
- **User/customer-level:** người dùng duy nhất, tenant, đối tác, vùng đã xác nhận bị ảnh hưởng.
- **Data-level:** giao dịch bị nghi sai, bản ghi có thể mất, dữ liệu nhạy cảm có khả năng bị tiếp cận.

Nếu chỉ có số request, có thể nói “220 request timeout”, **không** nói “220 khách hàng không thể dùng dịch vụ”. Nếu telemetry mất, ước lượng cần đi kèm **nguồn, giả định, phạm vi và sai số**.

## 3. Nhận diện khi nào thiếu dữ liệu vẫn phải xử lý khẩn

### 3.1. Trọng tâm là hậu quả nếu không hành động đúng lúc

Đặt ba câu hỏi song song:

- **Tổn hại tiềm năng có lớn hay khó đảo ngược không?** Mất dữ liệu nguồn, sai tiền, lộ dữ liệu nhạy cảm, nguy cơ an toàn, outage hành trình thiết yếu.
- **Cửa sổ ngăn hại còn bao lâu?** Job chuẩn bị chạy lại, rollout tăng traffic, token vẫn còn hiệu lực, hệ thống đóng sổ trong ít phút, replication chuẩn bị phát tán lỗi.
- **Có bước giảm hại nào đã được ủy quyền và đủ an toàn không?** Dừng rollout, cô lập luồng ghi sai, thu hồi quyền truy cập không hợp lệ, chuyển dịch vụ sang đường dự phòng đã kiểm thử.

Nếu tổn hại có thể cao và cửa sổ quyết định ngắn, **escalate sớm với mức tin cậy minh bạch**. Tuy nhiên, hành động nguy hiểm cũng phải được rà soát: restore đè dữ liệu production hoặc xóa log để “xóa dấu vết” có thể gây hại hơn.

### 3.2. Những tín hiệu cần escalation chuyên biệt

| Dấu hiệu ban đầu | Vì sao khẩn dù chưa có đủ số liệu | Ai nên tham gia |
|---|---|---|
| Có khả năng **mất dữ liệu không phục hồi** và job vẫn ghi/xóa | Mỗi lần chạy có thể làm mất thêm nguồn khôi phục | IC, chủ dữ liệu, DBA/đội lưu trữ |
| Có thể **lộ dữ liệu nhạy cảm** hoặc token quyền rộng | Thu hồi đường truy cập có thể ngăn mở rộng phơi nhiễm | Nhóm an ninh/bảo mật và đầu mối pháp lý khi phù hợp |
| Có **sai tiền, sai quyền hoặc sai kết quả nghiệp vụ trọng yếu** | Hậu quả có thể lan theo event/đối soát dù chỉ vài bản ghi sai | Chủ nghiệp vụ, chủ dữ liệu, on-call |
| **Một vùng/tenant mất hành trình thiết yếu** | Tỷ lệ toàn cầu có thể che outage gần như toàn phần của nhóm đó | IC, chủ dịch vụ, hỗ trợ khách hàng |
| **Hạn nghiệp vụ sắp hết** và chưa có workaround an toàn | Khôi phục sau hạn có thể không bù được nghĩa vụ bị bỏ lỡ | Chủ nghiệp vụ, IC, nhóm thực thi |
| **Canary/rollout sắp tăng quy mô** trong khi đã xác nhận lỗi | Blast radius có thể phình nhanh nếu không chặn | Release owner, on-call, IC |
| **Telemetry mất đúng tại khu vực lỗi** cùng bằng chứng độc lập | Metric “0 lỗi” có thể phản ánh “0 dữ liệu” | Observability owner, on-call và đội ở đường ingress |

**Lưu ý:** Các tín hiệu này gợi ý **khai báo hoặc escalation khẩn**, không mặc định tất cả là SEV1. Thang phân cấp dựa vào chính sách và thông tin có căn cứ tại thời điểm quyết định.

### 3.3. Ma trận quyết định nhanh

| Hậu quả nếu giả thuyết đúng | Cửa sổ hành động còn rộng, có thể đảo ngược | Cửa sổ ngắn, hại có thể tăng/không đảo ngược |
|---|---|---|
| **Hậu quả nhỏ, tác động đã khoanh vùng** | Thu thập thêm bằng chứng theo lịch trực, xác định owner | Đánh giá ưu tiên thao tác nhỏ, có thể cảnh báo chủ dịch vụ |
| **Hậu quả đáng kể** | Mở incident tạm thời, tăng đo lường và chuẩn bị mitigation | Huy động IC/chuyên trách, chọn bước giảm hại an toàn ngay |
| **Hậu quả đặc biệt nghiêm trọng** | Escalation và phân cấp thận trọng, thu chứng cứ song song | Escalation khẩn, ưu tiên chặn tổn hại và bảo toàn chứng cứ |

Ma trận **không đo xác suất** và không thay thế quy định về an toàn, dữ liệu hoặc bảo mật. Để dùng thực tế, mỗi tổ chức cần xác định hậu quả, ngưỡng, quyền ra quyết định và hành động được phép trong từng tình huống.

## 4. Gán severity tạm thời mà không biến phỏng đoán thành sự thật

### 4.1. Severity tạm thời là gì?

**Severity tạm thời (provisional severity)** là mức phân loại được đưa ra từ chứng cứ và rủi ro có căn cứ **tại một thời điểm**, có người chịu trách nhiệm và điều kiện đánh giá lại. Nó cho phép điều phối nguồn lực trước khi điều tra hoàn tất.

Một bản ghi nên có:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `severity_provisional` | Mức hiện hành theo chính sách | `SEV2` |
| `confidence` | Mức chắc chắn về đánh giá tác động | `low/medium/high` |
| `confirmed_impact` | Điều đã xảy ra được chứng minh | 3 synthetic requests thất bại, 1 phản ánh đã xác minh |
| `potential_impact` | Tổn hại có thể xảy ra nếu giả thuyết đúng | Một vùng/tenant có thể không dùng được checkout |
| `open_questions` | Khoảng trống có ảnh hưởng quyết định | Chưa biết số người dùng, đã thu tiền hay chưa |
| `decision_owner` | Người xác nhận theo quyền hạn | Incident Commander |
| `next_review_at` | Mốc xem lại khi chứng cứ mới xuất hiện | 09:15 ICT |
| `escalation_condition` | Dấu hiệu buộc nâng mức hoặc mời chuyên trách | Có sai tiền, mất dữ liệu hoặc lỗi lan sang vùng khác |

Trường `confidence` nên được gắn với **loại kết luận**. Ví dụ “độ tin cậy cao về việc permission sai” nhưng “thấp về số người đã truy cập”; không gom mọi sự không chắc chắn vào một mức chung rồi coi tất cả bằng nhau.

### 4.2. Không cố định severity từ một thang điểm trung bình

Một cách tính “30% availability + 30% latency + 40% số người dùng” có thể làm lạc hướng vì chỉ một bản ghi lộ thông tin nhạy cảm đã có hậu quả nghiêm trọng. Thay vào đó:

1. Tìm **hậu quả nghiêm trọng nhất có chứng cứ hợp lý** theo các tiêu chí của tổ chức.
2. Đánh dấu những điều **chưa xác nhận** và phần thiếu dữ liệu không cho phép kết luận.
3. Mở nhánh **ngoại lệ** đối với mất/sai/lộ dữ liệu, an toàn, nghĩa vụ và nhóm trọng yếu.
4. Chọn severity tạm thời theo **người được ủy quyền**, ghi **lý do**, không tự gán mức cao nhất chỉ để được chú ý.
5. Quy định rõ **khi nào** nâng/hạ mức và lưu lịch sử cùng severity đỉnh.

Điều này khác với việc giả định mọi kịch bản xấu nhất đều đang xảy ra. Có thể đồng thời nói: “SEV2 tạm thời theo bằng chứng gián đoạn hành trình” và “nguy cơ dữ liệu tài chính chưa loại trừ; sẽ nâng/escalate khi đối soát xác nhận”.

### 4.3. Severity khác priority trong tình huống thiếu dữ liệu

**Priority của hành động** thường phụ thuộc vào mức nguy hiểm của việc **trì hoãn**, còn severity dựa vào mức tác động của incident. Ví dụ:

- Canary chiếm 1% traffic, lỗi đã xác nhận nhưng chưa lan rộng: severity theo tác động hiện tại; **P0 dừng rollout** nếu sắp mở lên toàn bộ.
- Có nghi vấn ghi sai dữ liệu ở một nhóm nhỏ, job sẽ chạy lại: severity tạm thời theo hậu quả, **ưu tiên P0 kiểm tra và chặn job an toàn**.
- Một alert CPU cao chưa cho thấy ảnh hưởng đến người dùng hoặc dữ liệu: có thể chưa đủ điều kiện incident mức cao, nhưng vẫn cần kiểm tra vì sắp tới cao điểm tải.

Không tự suy mốc phản hồi SLA từ nhãn `P0` hay `SEV2`; tổ chức phải xác định chính sách.

### 4.4. Quy tắc nâng/hạ mức có chứng cứ

**Nâng mức** khi phát hiện phạm vi lớn hơn, hậu quả dữ liệu/an toàn, workaround thất bại, mất khả năng khống chế hoặc thời hạn nghiệp vụ ngắn hơn dự kiến.

**Hạ mức** khi có bằng chứng đáng tin rằng phạm vi/hậu quả thấp hơn dự đoán và đường gây hại đã khống chế; không hạ chỉ vì dashboard không còn cập nhật hoặc một thao tác rollback đã bắt đầu.

**Lưu severity đỉnh** khi sự cố đã ổn định. Đừng sửa lại timeline để khiến quyết định ban đầu có vẻ “luôn đúng”; postmortem cần hiểu thông tin có ở từng thời điểm.

## 5. Triage có giới hạn thời gian (time-boxed triage)

### 5.1. Tổ chức các lần đánh giá thay vì chờ một kết luận lớn

Một nhịp minh họa cho hành trình có rủi ro cao (không phải cam kết thời gian phổ quát):

| Giai đoạn | Việc cần đạt | Không cần đợi |
|---|---|---|
| **Ngay khi có tín hiệu đáng tin** | Người trực xác nhận tín hiệu, nhận diện loại hậu quả có thể lớn và báo IC/chuyên trách khi cần | Nguyên nhân gốc, đủ mẫu số, mọi khách hàng phản hồi |
| **Vòng triage đầu** | Ghi sự kiện tối thiểu, phân công owner, severity tạm thời, hành động an toàn, mốc cập nhật | Số liệu hoàn hảo hoặc báo cáo nguyên nhân chi tiết |
| **Vòng xác minh tiếp** | Tăng độ bao phủ bằng dữ liệu độc lập, kiểm tra tác động/dữ liệu, đánh giá hiệu quả mitigation | Postmortem hoặc thay đổi thiết kế lâu dài |
| **Sau khi ổn định** | Kiểm tra hậu quả tồn dư, xác nhận điều kiện khôi phục, bàn giao cải tiến | Giữ incident khẩn vô thời hạn khi không còn hại cấp bách |

Các mốc cụ thể phải do runbook xác định theo dịch vụ; với nguy cơ mất dữ liệu hoặc an toàn, **chặn hại có thể cần diễn ra ngay**, không chờ đến cuối một cửa sổ định sẵn.

### 5.2. Chia công việc song song trong Incident Command

Không nên để một người vừa dò log, vừa quyết định rollback, vừa soạn truyền thông và điều tra dữ liệu.

| Vai trò | Nhiệm vụ trong điều kiện thiếu dữ liệu |
|---|---|
| **Incident Commander (IC)** | Duy trì bức tranh chung; ghi quyết định tạm thời, nhịp cập nhật, owner, trigger escalation và tiêu chí khôi phục |
| **Technical lead/on-call** | Khoanh vùng, đề xuất khống chế an toàn, xác minh thay đổi và tác động kỹ thuật |
| **Observability/impact lead** | Định nghĩa mẫu số, phân tổ vùng/tenant, kiểm tra telemetry mất, tổng hợp chứng cứ người dùng |
| **Data/business lead** | Xác minh hậu quả, thời hạn nghiệp vụ, bất biến giao dịch, hậu quả tồn dư |
| **Security/privacy lead** | Xử lý nghi lộ thông tin và chứng cứ nhạy cảm theo quy trình riêng khi cần |
| **Communications/scribe** | Ghi timeline, quyết định, điều chưa biết và bản cập nhật đúng đối tượng |

Một nhóm nhỏ có thể gộp vai trò, nhưng cần chỉ rõ **ai là người quyết định** và ai đang thu bằng chứng. IC điều phối, không nhất thiết tự thực hiện mọi thao tác.

### 5.3. Hạn xác minh phải gắn với hậu quả nếu chậm

Thay vì “kiểm tra tiếp sau 30 phút” theo thói quen, hãy hỏi:

- Nếu job chạy lại sau 4 phút, có thể hoàn tất bước chặn/hủy an toàn **trước mốc đó** không?
- Nếu nghĩa vụ của đối tác hết hạn sau 10 phút, ai xác nhận đường thay thế và receipt **trước hạn**?
- Nếu nghi quyền truy cập sai còn mở, ai thu hồi hoặc hạn chế quyền và bảo toàn audit theo quy trình **ngay bây giờ**?
- Nếu sự cố mạng kéo dài làm mất telemetry, phương pháp độc lập nào kiểm chứng trong vài phút thay vì chờ exporter phục hồi?

Cửa sổ xác minh phải phản ánh **đồng hồ nghiệp vụ và nguy cơ**, không chỉ nhịp dashboard.

## 6. Khi quan sát bị lỗi: bổ sung bằng chứng độc lập

### 6.1. Kiểm tra sức khỏe của chính hệ thống đo lường

Trước khi kết luận “không có tác động”, kiểm tra:

- **Freshness:** lần cuối metric/log/event mới đến là khi nào?
- **Volume:** số mẫu có giảm bất thường vì traffic giảm thật hay vì exporter/collector lỗi?
- **Coverage:** những vùng, tenant, mobile/web, canary và tuyến edge nào được đo?
- **Sampling:** có đang chỉ lưu request thành công, chỉ lấy 1% trace hoặc bỏ timeout khỏi mẫu không?
- **Definition:** chỉ số đang đo request HTTP, thao tác nghiệp vụ, phiên hay người dùng duy nhất?
- **Clock alignment:** đồng hồ/cửa sổ có khác timezone, timestamp hoặc trễ ingestion không?

Ví dụ metric ở vùng Đông báo `0 errors` nhưng `request_count` cũng bằng 0, trong khi synthetic truy cập thất bại. Không thể suy tỷ lệ lỗi bằng 0; tỷ lệ lỗi **không xác định do mẫu số 0**. Ghi “không có dữ liệu đủ để tính” và chuyển sang nguồn độc lập.

### 6.2. Cặp nguồn kiểm chứng cho từng nghi ngờ

| Nghi ngờ | Bằng chứng thứ nhất | Bằng chứng độc lập cần tìm |
|---|---|---|
| Đăng nhập không khả dụng | Gateway timeout/5xx | Synthetic đăng nhập, RUM client, hỗ trợ khách hàng |
| Checkout không hoàn tất | API lỗi hoặc latency tăng | Sự kiện nghiệp vụ, tỷ lệ xác nhận đơn, đối soát thanh toán |
| Hàng đợi nghẽn | Queue depth tăng | Thời gian tuổi backlog, trạng thái công việc cuối và nhật ký downstream |
| Dữ liệu bị mất | Bản ghi không còn ở database | Event log, backup trước lỗi, xác minh ID ở nguồn sự thật khác |
| Dữ liệu sai | So sánh bất biến và kết quả đối soát | Chứng từ/nguồn độc lập, tập transaction ID |
| Nghi lộ dữ liệu | Cấu hình quyền không phù hợp | Kiểm thử quyền có kiểm soát, audit access, xác minh thời gian mở |
| Canary có thể lan rộng | Flag/rollout plan | Mẫu traffic thực tế, release controller và cảnh báo ở nhóm mới |

Hai dashboard lấy dữ liệu từ **cùng một exporter lỗi** không thực sự là hai nguồn độc lập. Ưu tiên đối chiếu đo lường từ phía người dùng, nguồn nghiệp vụ và hạ tầng có đường thu thập khác nhau.

### 6.3. Phép kiểm tra ưu tiên: chọn cái làm đổi quyết định

Khi dữ liệu thiếu, không cần thử mọi giả thuyết theo cùng mức ưu tiên. Chọn phép kiểm tra trả lời một trong ba câu:

1. **Có phải chặn hại ngay không?** Ví dụ job có thật đang ghi phá dữ liệu hay chỉ báo lỗi trong staging?
2. **Có phải mời thêm vai trò không?** Ví dụ tệp có chứa thông tin nhạy cảm và đường quyền sai có thực sự đọc được không?
3. **Có phải nâng/hạ severity không?** Ví dụ lỗi toàn vùng hay chỉ một endpoint phụ; có sai tiền hoặc chỉ client retry?

Kết quả kiểm tra phải có **người phụ trách, deadline và phương pháp thành công/thất bại**. Các kiểm tra chỉ giúp tìm nguyên nhân xa nhưng không đổi lựa chọn khẩn cấp có thể xếp sau mitigation an toàn.

### 6.4. Mã giả kiểm tra độ đầy đủ metric

```text
if newest_sample_age > freshness_limit:
    observation_status = "stale"
else if eligible_sample_count == 0:
    observation_status = "no_sample"
else if coverage_missing_critical_region:
    observation_status = "partial"
else:
    observation_status = "usable"

if observation_status != "usable":
    do_not_infer_zero_user_impact()
    request_independent_business_and_synthetic_checks()
    record_unknown_scope_and_next_review()
```

Đây là mã giả để minh họa nguyên tắc **phân loại chất lượng quan sát trước khi tin tỷ lệ lỗi**, không phải công thức severity hoặc cấu hình sản xuất.

## 7. Lựa chọn khống chế sớm mà không tạo sự cố thứ hai

### 7.1. Cân bằng nguy cơ không hành động với nguy cơ hành động sai

| Biện pháp có thể cân nhắc | Phù hợp khi | Rủi ro cần kiểm soát |
|---|---|---|
| **Dừng rollout/feature flag** | Phiên bản mới đang gây lỗi, blast radius sắp tăng | Flag có thể ảnh hưởng luồng khác; kiểm chứng trạng thái traffic sau khi dừng |
| **Cô lập job hoặc tạm dừng ghi** | Có dấu hiệu tiếp tục ghi sai/xóa dữ liệu | Dừng sai chỗ có thể mất transaction đang chạy hoặc tạo backlog |
| **Chuyển sang vùng/kênh dự phòng** | Đường chính không dùng được, dự phòng đã thử và dữ liệu phù hợp | Failover có thể gây split-brain, trùng giao dịch, mất thay đổi gần nhất |
| **Thu hẹp quyền/thu hồi secret** | Có nguy cơ truy cập dữ liệu trái phép | Có thể làm gián đoạn dịch vụ dùng token, cần kế hoạch an ninh |
| **Rollback ứng dụng** | Có quan hệ đáng tin với phiên bản vừa triển khai | Rollback code không tự sửa dữ liệu đã sai; migration có thể không tương thích |
| **Quan sát tăng cường** | Tín hiệu mơ hồ, nguy cơ hiện tại thấp và có đủ cửa sổ xác minh | Không phù hợp nếu đang có nguy cơ tổn hại khó đảo ngược |

**Không restore đè cơ sở dữ liệu production chỉ vì nghi dữ liệu sai**, cũng không xóa log/audit để “làm sạch” lỗi. Các thao tác có hậu quả dữ liệu hoặc bảo mật cần theo runbook và phê duyệt phù hợp.

### 7.2. Xác định điều kiện an toàn trước khi thao tác

Một quyết định giảm thiểu nên ghi:

- **Mục đích:** muốn ngăn điều gì tiếp tục xảy ra?
- **Điều kiện kích hoạt:** bằng chứng hoặc nghi ngờ đáng tin nào đủ để làm?
- **Người được quyền thực hiện:** on-call/IC/chủ dữ liệu/an ninh?
- **Ảnh hưởng phụ:** có làm gián đoạn người dùng, mất ghi, thay đổi quyền hoặc tạo trùng không?
- **Phương án khôi phục/rollback:** nếu biện pháp thất bại thì quay lại thế nào?
- **Phép xác minh sau thao tác:** metric, synthetic, transaction ID, audit nào chứng minh giảm hại?
- **Mốc đánh giá lại:** nếu kết quả chưa rõ sau thời gian phù hợp, ai quyết định bước tiếp?

Việc một lệnh được chạy thành công **không đồng nghĩa mitigation hiệu quả**. Kiểm chứng ở ranh giới người dùng và dữ liệu nghiệp vụ.

## 8. Truyền thông khi chưa thể kết luận

### 8.1. Truyền thông tốt không đòi hỏi có mọi câu trả lời

Trong tình huống khẩn cấp, người liên quan cần biết **cái gì đã xác nhận, cái gì chưa rõ và nhóm đang làm gì**. Tránh hai cực đoan: im lặng chờ dữ liệu đủ hoặc công bố giả thuyết như sự thật.

Một cập nhật nội bộ nên có:

1. **Trạng thái và thời điểm:** đang điều tra/giảm thiểu/đang xác nhận khôi phục.
2. **Tác động đã xác nhận:** diễn đạt theo người dùng, không chỉ host/service.
3. **Phạm vi đang điều tra:** tách rủi ro với thực tế; nêu dữ liệu thiếu.
4. **Mức phân cấp tạm thời và độ chắc chắn:** người ra quyết định, tiêu chí đánh giá lại.
5. **Hành động và owner:** đang chặn hại hoặc kiểm tra điều gì.
6. **Mốc cập nhật tiếp:** theo nhịp incident đã thống nhất hoặc mốc ra quyết định gần nhất.

### 8.2. Ví dụ cập nhật nội bộ

> **09:12 ICT — Đang điều tra sự cố checkout vùng Đông**
>
> - **Đã xác nhận:** 2 điểm synthetic checkout thất bại; một phản ánh từ khách hàng đã được xác minh.
> - **Chưa rõ:** Số người dùng/tenant bị ảnh hưởng; telemetry vùng Đông trễ 8 phút; trạng thái tiền của các giao dịch timeout.
> - **Rủi ro có căn cứ:** Có thể gián đoạn hành trình thanh toán trọng yếu; chưa có bằng chứng giao dịch thu trùng.
> - **Severity:** SEV2 **tạm thời** theo tiêu chí minh họa; IC sẽ đánh giá lại sau xác minh tác động.
> - **Hành động:** On-call chặn rollout mới và kiểm tra đường thanh toán; chủ thanh toán đối soát các giao dịch nghi ngờ.
> - **Mốc tiếp theo:** 09:17 ICT hoặc sớm hơn nếu phát hiện sai tiền, lan vùng hoặc không thể khống chế.

Nhãn `SEV2` trong ví dụ là **giả định minh họa**. Không sao chép mức này vào mọi incident tương tự; tổ chức có thể có tiêu chí khác.

### 8.3. Ví dụ cập nhật ra bên ngoài

> “Chúng tôi đang điều tra tình trạng một số khách hàng có thể gặp khó khăn khi hoàn tất thanh toán. Chúng tôi đã ghi nhận các trường hợp thất bại và đang xác định phạm vi ảnh hưởng. Nhóm kỹ thuật đang thực hiện biện pháp giảm thiểu và kiểm tra trạng thái giao dịch. Chúng tôi sẽ cập nhật thêm sau khi có thông tin được xác minh.”

Không nói “tất cả giao dịch đều an toàn” khi chưa đối soát; cũng không tuyên bố “dữ liệu đã bị lộ” chỉ từ một thay đổi quyền chưa xác minh. Khi có khả năng liên quan dữ liệu nhạy cảm hoặc nghĩa vụ pháp lý, dùng kênh và quy trình phê duyệt của bộ phận có thẩm quyền.

### 8.4. Quy tắc dùng từ để biểu đạt mức chắc chắn

| Thay vì | Nên viết |
|---|---|
| “Không có khách hàng nào bị ảnh hưởng” khi mất telemetry | “Chưa xác định được số khách hàng bị ảnh hưởng; đang kiểm tra nguồn độc lập” |
| “Dữ liệu bị đánh cắp” khi mới phát hiện quyền công khai | “Đã phát hiện khả năng truy cập ngoài quyền; đang điều tra bằng chứng truy cập thực tế” |
| “Sự cố đã giải quyết” sau khi bấm rollback | “Đã thực hiện rollback; đang kiểm chứng hành trình và dữ liệu sau thay đổi” |
| “100% người dùng sẽ lỗi” vì canary có vấn đề | “Đã xác nhận lỗi trên canary; nếu rollout tiếp tục, phạm vi có nguy cơ tăng” |
| “Chỉ một khách hàng nên tác động thấp” | “Đang đánh giá hậu quả thực tế và mức trọng yếu của hành trình ở khách hàng này” |

## 9. Quy trình quyết định và đánh giá lại liên tục

```mermaid
flowchart TD
    A["Nhận tín hiệu bất thường"] --> B["Xác nhận nguồn, hành trình và thời điểm"]
    B --> C{"Có dấu hiệu hại lớn hoặc hạn ngăn hại ngắn?"}
    C -->|"Có / nghi ngờ có căn cứ"| D["Escalate IC và vai trò chuyên trách"]
    C -->|"Chưa có căn cứ"| E["Triage có giới hạn thời gian và owner"]
    D --> F["Khai báo SEV tạm thời; chọn khống chế an toàn"]
    E --> F
    F --> G["Ghi confirmed / potential / unknown"]
    G --> H["Kiểm tra telemetry và nguồn độc lập"]
    H --> I["Mitigate; xác minh user journey và dữ liệu"]
    I --> J{"Có bằng chứng mới hoặc nguy cơ còn tăng?"}
    J -->|"Có"| K["IC cập nhật severity, priority, truyền thông"]
    K --> G
    J -->|"Không"| L{"Tiêu chí phục hồi đã được xác minh?"}
    L -->|"Chưa"| G
    L -->|"Đạt"| M["Xác nhận trạng thái, lưu severity đỉnh, chuyển hậu kiểm"]
```

Điểm quan trọng của sơ đồ là **vòng lặp đánh giá lại**: không gán severity một lần rồi quên, cũng không để trạng thái tạm thời tồn tại vô thời hạn khi đã có bằng chứng mới.

### 9.1. Nhật ký quyết định tối thiểu

Ví dụ ba thời điểm của một incident:

| Thời điểm | Bằng chứng mới | Quyết định | Điều chưa biết |
|---|---|---|---|
| 09:05 | Synthetic lỗi; exporter vùng Đông trễ | Khai báo incident sơ bộ, giao on-call kiểm tra, mời IC | Phạm vi người dùng, trạng thái thanh toán |
| 09:11 | Xác nhận 20% checkout attempts trong vùng thất bại; rollback đã khởi động | IC xác nhận SEV theo chính sách, thông báo phạm vi vùng, tiếp tục mitigation | Có giao dịch sai tiền hay không |
| 09:21 | Checkout thành công trở lại; đối soát phát hiện một số đơn pending | Chuyển sang xác nhận phục hồi nghiệp vụ; giữ lịch sử severity đỉnh | Các đơn pending đã thu tiền hay chưa |

Bảng chỉ minh họa trình tự, không ấn định khoảng thời gian cố định hoặc mức SEV. Mỗi quyết định phải gắn với **bằng chứng có tại thời điểm đó**, không chỉnh sửa hồi tố để phù hợp kết luận sau cùng.

## 10. Sáu tình huống thực hành khi dữ liệu ban đầu không đủ

### Tình huống A — Dashboard trống, khách hàng phản ánh outage

Vùng A đột ngột không có request mới trên dashboard, nên error rate bằng `0%` trong biểu đồ. Hai khách hàng vùng A phản ánh không đăng nhập được; synthetic cũng thất bại.

**Điều đã biết:** nguồn đo có thể mất; có bằng chứng độc lập về thất bại ở hành trình đăng nhập.

**Điều chưa biết:** số người dùng và tenant; ứng dụng có lỗi trước khi request vào backend không.

**Quyết định ban đầu:** không dùng `0%` để hạ severity; mở incident theo hậu quả đang có căn cứ, ghi mức tạm thời, kiểm tra ingress/edge và mạng vùng A. Nếu vùng A phục vụ nhóm trọng yếu, đánh giá escalation theo chính sách.

**Xác minh tiếp:** synthetic ở nhiều điểm, metric edge, RUM, nguồn hỗ trợ; khi lưu lượng trở lại, đo tỷ lệ đăng nhập thành công **trong vùng A**, không chỉ toàn cầu.

### Tình huống B — Job xóa dữ liệu, chưa biết backup có phục hồi được

Một job dọn dẹp bắt đầu xóa bản ghi ngoài phạm vi. Chỉ phát hiện 9 bản ghi đã mất; job tiếp tục chạy, backup chưa được thử restore.

**Điều đã biết:** có dấu hiệu xóa sai và đường gây hại còn hoạt động.

**Điều chưa biết:** tổng bản ghi, khả năng phục hồi, ảnh hưởng downstream.

**Quyết định ban đầu:** **escalation dữ liệu khẩn**, IC/DBA đánh giá cách dừng job an toàn, bảo vệ bản sao và log có thể dùng để khôi phục. Severity tạm thời theo rủi ro và loại dữ liệu, không tự hạ vì “mới 9 bản ghi”.

**Xác minh tiếp:** ID đã xóa, phạm vi job, bản gốc/backup trước sự cố, restore thử trong môi trường cô lập và đối soát. Không restore đè production khi chưa có kế hoạch.

### Tình huống C — Canary lỗi nhưng rollout tự động sắp mở rộng

Canary chỉ chiếm 0,5% traffic và có timeout tăng, nhưng controller chuẩn bị nâng lên 100% trong 4 phút.

**Điều đã biết:** lỗi trên canary và lịch rollout sắp tăng phạm vi.

**Điều chưa biết:** lỗi có tái hiện ở mọi vùng/thiết bị khi mở rộng không.

**Quyết định ban đầu:** mức tác động hiện tại cần đo theo canary; **priority dừng rollout khẩn** có thể rất cao. Không báo “100% người dùng đã mất dịch vụ”. Giao release owner xác nhận thực sự đã dừng tăng traffic.

**Xác minh tiếp:** kết quả hành trình canary sau rollback hoặc cô lập, người dùng đã chịu tác động, điều kiện an toàn để triển khai lại.

### Tình huống D — Một đối tác không nhận báo cáo trước hạn

Hệ thống có hàng trăm đối tác; chỉ một đối tác phản ánh file đối soát không được nhận. Hạn nghiệp vụ còn 12 phút, được người phụ trách nghiệp vụ xác nhận. API xuất báo cáo trả `202 Accepted`.

**Điều đã biết:** bên nhận chưa xác nhận file, trong khi API chỉ chứng minh đã nhận yêu cầu.

**Điều chưa biết:** job hoàn tất chưa, file có đúng, kênh nhận có lỗi không.

**Quyết định ban đầu:** mở triage khẩn theo **hậu quả bỏ lỡ hạn**, ưu tiên chứng minh nhận file hoặc chuyển kênh dự phòng đã phê duyệt; IC phân loại tác động theo chính sách, không dựa vào số đối tác nhỏ.

**Xác minh tiếp:** kết quả xử lý bất đồng bộ, checksum/file count, receipt của bên nhận, khả năng gửi trùng và tính đúng đắn.

### Tình huống E — Có quyền đọc sai, nhưng audit chưa thấy truy cập

Một đối tượng chứa thông tin nhạy cảm có thể đọc công khai do cấu hình sai trong 15 phút. Audit log chỉ có đủ dữ liệu cho 10 phút cuối, không ghi nhận lượt tải trong khoảng này.

**Điều đã biết:** đường đọc ngoài quyền tồn tại; log không bao phủ toàn bộ thời gian.

**Điều chưa biết:** có ai truy cập trong 5 phút đầu, có bản sao ở CDN/proxy hay không.

**Quyết định ban đầu:** **escalate an ninh ngay**, thu hồi quyền theo runbook, bảo toàn bằng chứng; đánh giá severity tạm thời theo mức nhạy cảm và chính sách. Không ghi “đã bị đánh cắp”, cũng không ghi “không ai xem”.

**Xác minh tiếp:** audit theo các đường truy cập, phân loại dữ liệu, token/cache, khả năng phơi nhiễm và yêu cầu truyền thông do bộ phận được ủy quyền quyết định.

### Tình huống F — Chỉ có cảnh báo CPU, chưa thấy hậu quả người dùng

Một pod của dịch vụ gợi ý có CPU 95% trong 2 phút, nhưng request latency, synthetic, hiệu năng hành trình mua hàng và dữ liệu vẫn ở mức bình thường; auto-scaling đang tăng công suất, không có ngưỡng an toàn sắp bị vượt.

**Điều đã biết:** có bất thường tài nguyên, chưa có bằng chứng suy giảm ở hành trình người dùng.

**Điều chưa biết:** có nhóm ít lưu lượng bị che bởi trung bình hay không, scaling có hiệu quả không.

**Quyết định ban đầu:** kiểm tra theo on-call và lập mốc theo dõi; không tự động huy động SEV1 chỉ vì CPU cao. Nếu xuất hiện lỗi theo nhóm hoặc khả năng cạn tài nguyên trong thời gian ngắn, đánh giá lại priority và tình trạng khẩn.

**Xác minh tiếp:** capacity, latency theo phân tổ, SLO/error budget, trạng thái scaling và ngưỡng cảnh báo phù hợp.

Sáu ví dụ cho thấy **thiếu dữ liệu không phải lý do ngừng hành động**, nhưng việc hành động phải tương xứng với **bằng chứng, hậu quả và cửa sổ ngăn hại**, không chỉ dựa vào cảm giác khẩn cấp.

## 11. Mẫu runbook và hồ sơ quyết định tạm thời

### 11.1. Các trường nên chuẩn hóa

Ví dụ YAML sau là **mẫu ghi chép** để huấn luyện, không phải file cấu hình có hiệu lực hoặc một chính sách bắt buộc:

```yaml
incident_id: INC-UNKNOWN-IMPACT-EXAMPLE
service: checkout
state: investigating
severity:
  current: SEV2
  provisional: true
  peak_observed: SEV2
  decision_owner: incident-commander
  confidence: low
observations:
  - "09:06 ICT: synthetic checkout thất bại tại 2 điểm vùng Đông"
  - "09:07 ICT: một phản ánh người dùng đã xác minh"
telemetry:
  source: regional-checkout-dashboard
  freshness: "trễ 8 phút"
  coverage: partial
confirmed_impact:
  journey: checkout
  users_unique: unknown
  tenants: unknown
  regions: ["Đông - synthetic đã xác minh lỗi"]
potential_impact:
  description: "Checkout vùng Đông có thể bị suy giảm"
  evidence: "Synthetic failure và khoảng trống metric"
critical_unknowns:
  - "Có giao dịch bị thu tiền nhưng đơn chưa xác nhận không?"
  - "Bao nhiêu người dùng duy nhất bị ảnh hưởng?"
actions:
  - owner: checkout-oncall
    task: "Kiểm tra end-to-end và rollback nếu đủ điều kiện"
    verification: "Journey success và trạng thái rollout"
  - owner: payment-owner
    task: "Đối soát transaction ID trong cửa sổ nghi ngờ"
    verification: "Không có thu trùng/mất trạng thái ngoài danh sách xử lý"
next_review_at: "09:17 ICT"
escalate_if:
  - "Phát hiện sai tiền hoặc dữ liệu không thể khôi phục"
  - "Lỗi lan sang vùng hoặc tenant khác"
  - "Không còn biện pháp giảm thiểu an toàn"
```

Trong thực tế, cần ghi **thời điểm/timestamp chính xác, timezone, ID bằng chứng, người cập nhật và quyền truy cập**, nhưng không đưa dữ liệu nhạy cảm hoặc token sống vào hồ sơ chung. Trường `users_unique: unknown` cố ý không dùng số 0.

### 11.2. Điều kiện thành công của lần xác minh tiếp

Mỗi giả thuyết chưa rõ phải đi kèm **cách kiểm tra và kết quả khiến quyết định thay đổi**:

| Điều chưa rõ | Phép kiểm tra | Nếu xác nhận có hại | Nếu bác bỏ với bằng chứng tốt |
|---|---|---|---|
| Checkout có thu tiền trùng? | Đối soát ID giao dịch từ nguồn độc lập | Escalate chủ dữ liệu/nghiệp vụ; khống chế đường ghi sai | Thu hẹp phạm vi correctness, vẫn xử lý timeout |
| Vùng Đông bị outage toàn phần? | Synthetic, RUM, edge và tập eligible journeys | Nâng/giữ severity theo tác động của vùng | Xem lại mức phạm vi, xác minh phần chưa đo |
| Secret có bị dùng ngoài quyền? | Audit, khả năng token còn hiệu lực, kiểm tra hành vi có kiểm soát | Quy trình an ninh và hậu quả tương ứng | Không kết luận an toàn vượt quá phạm vi log đã kiểm tra |
| Job có thể gây mất dữ liệu thêm? | Quan sát trạng thái scheduler, transaction/replication, chủ dữ liệu xác nhận | Ưu tiên chặn an toàn, bảo vệ bản tốt | Tiếp tục điều tra tác động đã xảy ra, không chặn vô điều kiện |
| Một alert CPU là nhiễu? | Phân tổ SLI, synthetic, capacity và xu hướng | Nâng mức ứng cứu nếu xuất hiện tác động | Theo dõi, cập nhật tuning alert và hậu kiểm |

Một phép kiểm tra “không tìm thấy lỗi” chỉ giúp **bác bỏ trong phạm vi và độ bao phủ của phép kiểm tra**. Không mở rộng thành kết luận “toàn bộ hệ thống không bị ảnh hưởng” khi còn vùng hoặc khoảng thời gian chưa đo.

## 12. Xác nhận khôi phục và đóng vòng bất định

### 12.1. Không nhầm giữa mitigation và recovery

- **Mitigation:** dừng/giảm tác động đang xảy ra, như dừng rollout hoặc khống chế quyền truy cập.
- **Recovery:** hành trình người dùng và trạng thái nghiệp vụ trở lại điều kiện chấp nhận được, được kiểm chứng bằng bằng chứng mới.
- **Resolution:** incident đạt tiêu chí đóng theo chính sách; hậu quả còn tồn dư có thể phải xử lý trong incident hoặc chuyển thành đầu việc có owner được phê duyệt.
- **Postmortem:** phân tích chuỗi sự kiện và điều kiện hệ thống để cải thiện phát hiện, ứng phó và phòng ngừa; không đổ lỗi cá nhân.

Một job đã dừng không có nghĩa dữ liệu đã được khôi phục; rollback thành công không nghĩa giao dịch pending đã đối soát; quyền truy cập đóng không nghĩa mọi bản sao của dữ liệu lộ đã được thu hồi.

### 12.2. Bộ tiêu chí xác nhận tối thiểu

| Chiều | Bằng chứng cần xem | Điều không nên dùng thay thế |
|---|---|---|
| Availability | Hành trình end-to-end thành công cho **nhóm đã bị ảnh hưởng** | Pod ready hoặc tổng HTTP 200 đẹp |
| Latency | Thao tác hoàn tất trong thời hạn hữu ích; backlog về mức chấp nhận | p50 server riêng lẻ |
| Correctness | Giao dịch đúng, không trùng, dữ liệu nhất quán, đã đối soát tập nghi ngờ | Chỉ số 5xx trở lại bình thường |
| Phạm vi | Vùng/tenant/phiên bản bị lỗi đã được kiểm tra đủ | Chỉ global average |
| Bảo mật/dữ liệu | Đường gây hại đã đóng, chứng cứ được bảo toàn, phần tồn dư có owner | Không thấy log truy cập trong khoảng log thiếu |
| Ổn định | Không tái diễn trong khoảng quan sát theo runbook | Chỉ một kiểm tra synthetic thành công |
| Truyền thông | Người liên quan nhận cập nhật chính xác về kết quả và phần chưa kết luận | Tự động đóng ticket không giải thích |

Khi có dữ liệu mới, **nâng hoặc hạ severity bằng lý do có thể kiểm chứng**, giữ severity đỉnh lịch sử. Nếu hệ thống đã phục hồi nhưng còn giao dịch cần sửa, ghi rõ số lượng, owner, mốc xử lý và trạng thái thông báo.

## 13. Diễn tập và postmortem khi thông tin khởi đầu bị thiếu

### 13.1. Ba bài diễn tập ngắn

**Diễn tập 1 — Telemetry mất một vùng:** Người tham gia chỉ có dashboard toàn cục bình thường và synthetic lỗi ở một điểm. Sau đó nhận thêm số liệu edge trễ và phản ánh khách hàng. Yêu cầu khai báo incident tạm thời, phân biệt dữ liệu thiếu với bằng chứng không có hại, chọn cách kiểm chứng độc lập.

**Diễn tập 2 — Một đối tượng dữ liệu có nguy cơ bị hủy:** Có backup nhưng chưa từng thử restore; job chuẩn bị chạy lại. Yêu cầu chọn hành động khống chế có quyền hạn, bảo toàn chứng cứ, phân cấp tạm thời và cách chứng minh khôi phục đúng.

**Diễn tập 3 — Canary cần quyết định trong vài phút:** Cung cấp tỷ lệ lỗi canary, lịch rollout và baseline. Yêu cầu tách tác động đã xảy ra với nguy cơ dự báo, quyết định dừng rollout hay không và xác nhận công cụ triển khai thực sự ngừng tăng traffic.

Chấm kết quả theo **tính rõ ràng của bằng chứng, thời điểm ra quyết định, sự phù hợp của hành động với hậu quả, quyền hạn và cách cập nhật**, không chỉ theo việc người tham gia chọn trúng một nhãn SEV cố định.

### 13.2. Câu hỏi postmortem không đổ lỗi

- Vì sao nhóm thiếu **journey SLI** hoặc số liệu theo vùng/tenant khi incident bắt đầu?
- Hệ thống đo có cảnh báo **telemetry stale, missing sample và coverage gap** không?
- Có phải đội trực đợi con số phần trăm đủ lớn mới khai báo incident? Điều kiện ngoại lệ có rõ không?
- Có dấu hiệu “**deadline để tránh hại**” nhưng không được truyền đến on-call/IC không?
- Các vai trò bảo mật, dữ liệu và nghiệp vụ có được mời đúng lúc không?
- Người ra quyết định có ghi **bằng chứng, độ bất định, hành động, chủ việc và mốc xét lại** không?
- Có thao tác khẩn nào gây hậu quả phụ vì thiếu giới hạn quyền/phương án rollback?
- “Resolved” có được xác nhận bằng kết quả thật ở người dùng và dữ liệu, hay chỉ bằng dashboard xanh?

Chuyển kết luận thành cải tiến có **owner, hạn và tiêu chí nghiệm thu**: thêm kênh synthetic độc lập, chỉ số completeness của telemetry, cảnh báo theo hành trình nghiệp vụ, rule ngoại lệ cho mất/lộ dữ liệu, checklist trước rollback/failover, kịch bản diễn tập mất quan sát và mẫu cập nhật sự cố chưa đủ bằng chứng.

## 14. Checklist quyết định trong phút đầu

- [ ] Đã nêu **tín hiệu nào được xác nhận**, lúc nào, từ nguồn nào, tác động tới hành trình/tài sản gì.
- [ ] Đã phân biệt **confirmed impact / potential impact / unknown**, không dùng `unknown = 0`.
- [ ] Đã hỏi về **tổn hại khó đảo ngược, dữ liệu nhạy cảm, sai tiền, an toàn, deadline hoặc nguy cơ rollout lan rộng**.
- [ ] Đã kiểm tra **tính đầy đủ của telemetry**: freshness, volume, coverage, sampling, định nghĩa mẫu số.
- [ ] Có **nguồn độc lập** để xác minh khi dashboard mâu thuẫn hoặc mất dữ liệu.
- [ ] Đã quyết định có cần **khai báo incident và mời IC/chuyên trách** theo quy định hay không; lý do được ghi.
- [ ] **Severity tạm thời** có owner, mức tin cậy, căn cứ, trigger nâng/hạ và mốc đánh giá lại.
- [ ] **Priority hành động** có liên hệ với hậu quả của việc trì hoãn, cửa sổ thời gian và điều kiện an toàn.
- [ ] Biện pháp khống chế có **quyền phê duyệt, phương án rollback và bằng chứng hiệu quả**.
- [ ] Truyền thông tách bạch **đã xác nhận, đang nghi ngờ, chưa biết và cập nhật tiếp theo**.
- [ ] Sau mitigation, đã kiểm tra **người dùng, dữ liệu, backlog, vùng/tenant bị tác động và hậu quả tồn dư**.
- [ ] Timeline giữ **severity đỉnh và quyết định theo từng thời điểm**, sẵn sàng cho postmortem và cải tiến runbook.

**Ghi nhớ:** Trong sự cố, hoàn toàn có thể **chưa biết mọi thứ nhưng vẫn biết đủ để hành động**. Điều kiện là không đánh đồng sự thiếu dữ liệu với an toàn, không biến dự báo thành sự thật và không chọn thao tác nguy hiểm chỉ để phản ứng nhanh. Hãy ghi chứng cứ cùng độ bất định, đánh giá hậu quả nếu chậm, huy động người có thẩm quyền, khống chế an toàn, kiểm chứng độc lập và cập nhật severity cho tới khi người dùng cùng dữ liệu thực sự khôi phục.
