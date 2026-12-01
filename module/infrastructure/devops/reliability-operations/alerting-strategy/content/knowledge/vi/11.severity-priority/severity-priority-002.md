# Xây dựng ma trận phân loại theo tác động người dùng

Trong **DEVOPS_ALERTING_STRATEGY**, severity của một cảnh báo phải mô tả mức độ ảnh hưởng mà người dùng hoặc hoạt động kinh doanh đang chịu. Một ma trận phân loại tốt giúp các đội đưa ra quyết định nhất quán: sự cố nào cần page ngay, sự cố nào cần xử lý trong ca trực và vấn đề nào có thể theo dõi hoặc đưa vào backlog.

Không nên gán severity chỉ dựa trên tên metric, mức sử dụng CPU hoặc số lượng pod restart. Một thành phần có thể báo đỏ nhưng người dùng vẫn được phục vụ nhờ dự phòng; ngược lại, một lỗi chỉ xuất hiện ở một tenant có thể gây mất dữ liệu nghiêm trọng. Hãy bắt đầu từ kết quả mà người dùng không thể thực hiện, mức độ thiệt hại và thời gian họ có thể chịu đựng.

## 1. Phân biệt severity và priority

Hai khái niệm thường được dùng cùng nhau nhưng trả lời hai câu hỏi khác nhau:

- **Severity (mức độ nghiêm trọng):** tác động của sự cố tới người dùng, dữ liệu, chức năng và hoạt động dịch vụ lớn đến đâu.
- **Priority (độ ưu tiên xử lý):** đội ngũ cần xử lý việc này trước những công việc khác đến mức nào, xét cả severity, thời hạn, xu hướng, nghĩa vụ vận hành và nguồn lực.

Ví dụ, một lỗi làm sai dữ liệu của một nhóm khách hàng có thể có phạm vi hẹp nhưng severity cao vì hậu quả khó đảo ngược. Một yêu cầu cải thiện hiệu năng có phạm vi rộng nhưng chưa gây suy giảm trải nghiệm có thể có priority thấp hơn. Không nên dùng priority để làm nhẹ severity hoặc dùng severity làm thứ tự công việc duy nhất.

Ma trận trong bài này xác định severity từ tác động người dùng. Sau đó, đội vận hành có thể dùng severity cùng thời hạn phản ứng, deadline nghiệp vụ, dependency và khả năng khắc phục để sắp xếp priority.

## 2. Thu thập bằng chứng về tác động

Trước khi chọn mức độ, hãy mô tả sự cố bằng dữ liệu có thể kiểm chứng. Các chiều đánh giá chính gồm:

| Chiều tác động | Câu hỏi cần trả lời | Bằng chứng thường dùng |
|---|---|---|
| Phạm vi (reach) | Bao nhiêu người dùng, tenant, vùng hoặc giao dịch bị ảnh hưởng? | Unique affected users/tenants, request volume, tỷ lệ lỗi theo vùng, số giao dịch thất bại |
| Mức độ (severity of effect) | Người dùng bị chậm, bị chặn hoàn toàn hay nhận kết quả sai? | Availability, latency percentile, business success rate, dữ liệu sai/mất/trùng |
| Tầm quan trọng của chức năng | Chức năng bị ảnh hưởng có phải luồng cốt lõi hoặc có thời hạn không? | Đăng nhập, thanh toán, đặt hàng, xử lý dữ liệu, báo cáo hoặc chức năng phụ |
| Thời gian và xu hướng | Tình trạng kéo dài bao lâu, đang lan rộng hay tự phục hồi? | Thời lượng, burn rate, tốc độ tăng lỗi, số vùng/tenant mới bị ảnh hưởng |
| Phương án thay thế | Người dùng có thể tiếp tục công việc bằng cách khác không? | Fallback, retry an toàn, chuyển vùng, quy trình thủ công, thông báo hướng dẫn |
| Rủi ro dữ liệu và an toàn | Có nguy cơ mất, sai, lộ dữ liệu hoặc thực hiện giao dịch sai không? | Đối soát, audit log, integrity check, security signal, kết quả xử lý nghiệp vụ |

Hãy mô tả tác động theo hành vi người dùng. “Queue depth tăng 40.000” là một chỉ số kỹ thuật; “giao dịch đang chờ xử lý, công việc lâu nhất đã trễ 15 phút so với cam kết 2 phút” cho biết hậu quả rõ hơn.

### Đo phạm vi đúng cách

Khi có thể, hãy nêu cả tỷ lệ và số lượng tuyệt đối. Ví dụ: 6% trên 50.000 request hợp lệ trong 5 phút tương đương khoảng 3.000 request lỗi trong cùng phạm vi. Với hệ thống nhiều tenant, hãy cho biết số tenant bị ảnh hưởng và liệu một tenant lớn có chiếm phần lớn traffic hay không.

Không đồng nhất số request lỗi với số người dùng duy nhất. Một người có thể gửi nhiều request; một request có thể phục vụ một thao tác nghiệp vụ có giá trị khác nhau. Nếu không có dữ liệu nhận diện người dùng đáng tin cậy, hãy ghi rõ phạm vi hiện biết và phần chưa xác định.

Chọn mẫu số nhất quán theo SLI: cùng dịch vụ, môi trường, endpoint, vùng và cửa sổ thời gian. Tỷ lệ lỗi của một endpoint không được nhân với tổng traffic toàn hệ thống nếu hai tập dữ liệu không cùng phạm vi.

## 3. Xác định các mức tác động

Trước khi lập ma trận P1–P4, phân loại tác động người dùng thành bốn mức. Đây là thang tham khảo; tổ chức cần điều chỉnh theo sản phẩm, SLO và cam kết dịch vụ.

| Mức tác động | Mô tả | Ví dụ |
|---|---|---|
| **Critical** | Người dùng không thể hoàn tất chức năng cốt lõi; dữ liệu có thể mất/sai hoặc có rủi ro bảo mật nghiêm trọng; không có workaround an toàn | Không thể thanh toán, đăng nhập diện rộng bị chặn, giao dịch bị ghi nhận sai hoặc dữ liệu bị hỏng |
| **Major** | Chức năng quan trọng suy giảm đáng kể hoặc một nhóm lớn người dùng bị chặn; workaround hạn chế hoặc không đáp ứng nhu cầu | Một vùng không xử lý được đơn hàng, tỷ lệ giao dịch lỗi tăng cao, độ trễ khiến luồng chính thường xuyên timeout |
| **Moderate** | Một phần chức năng hoặc nhóm người dùng bị ảnh hưởng; phần lớn hoạt động vẫn tiếp tục hoặc có workaround chấp nhận được | Một endpoint phụ chậm, một nhóm tenant gặp lỗi có thể thao tác lại an toàn |
| **Minor** | Tác động nhỏ, tạm thời hoặc chưa có bằng chứng người dùng bị ảnh hưởng; chức năng cốt lõi vẫn bình thường | Một replica restart nhưng traffic được phục vụ bởi replica khác; dashboard nội bộ hiển thị chậm |

Phạm vi và mức độ không phải cùng một thứ. Một sự cố Critical trong một tenant vẫn có thể cần xử lý khẩn cấp nếu gây mất dữ liệu hoặc ngăn một nghiệp vụ thiết yếu. Một sự cố rộng ở chức năng phụ có thể có severity thấp hơn sự cố hẹp ở chức năng cốt lõi.

## 4. Ma trận severity theo phạm vi và mức độ tác động

Dùng hai trục để có quyết định ban đầu:

- **Trục dọc:** mức độ tác động tới chức năng hoặc kết quả người dùng (Critical, Major, Moderate, Minor).
- **Trục ngang:** phạm vi ảnh hưởng (rộng, giới hạn, nhỏ/chưa xác định).

| Mức tác động \ Phạm vi | Rộng: nhiều vùng/tenant hoặc phần lớn traffic | Giới hạn: một vùng/nhóm lớn/luồng quan trọng | Nhỏ: một nhóm hẹp hoặc chưa có bằng chứng lan rộng |
|---|---|---|---|
| **Critical** | P1 | P1 | P1 nếu có mất/sai dữ liệu, rủi ro an toàn/bảo mật hoặc chức năng cốt lõi không thể thay thế; nếu chưa xác minh, phân loại tạm thời và điều tra khẩn cấp |
| **Major** | P1 | P2 | P2, có thể nâng nếu xu hướng lan rộng hoặc không có workaround |
| **Moderate** | P2 | P3 | P3 |
| **Minor** | P3 | P4 | P4 |

Ma trận là điểm khởi đầu, không phải phép tính tự động. Trước khi chốt severity, áp dụng các yếu tố điều chỉnh ở phần tiếp theo. Nếu có nguy cơ nghiêm trọng về tính toàn vẹn dữ liệu, bảo mật hoặc an toàn, không hạ mức chỉ vì số người dùng quan sát được đang ít.

## 5. Quy tắc điều chỉnh mức độ

Sau khi tra ma trận, xem xét các yếu tố có thể nâng hoặc giữ mức severity:

- **Chức năng cốt lõi:** đăng nhập, thanh toán, tạo đơn hoặc xử lý dữ liệu quan trọng thường cần mức phản ứng cao hơn chức năng phụ có thể trì hoãn.
- **Tính không thể đảo ngược:** mất dữ liệu, ghi nhận giao dịch sai hoặc lộ thông tin có thể cần P1 ngay cả khi phạm vi ban đầu nhỏ.
- **Workaround:** workaround chỉ được xem là có hiệu quả nếu người dùng thực sự có thể hoàn tất công việc, an toàn và trong thời hạn chấp nhận được. Một workaround thủ công quá chậm hoặc dễ gây sai sót không làm giảm severity đáng kể.
- **Xu hướng:** phạm vi tăng nhanh, nhiều vùng/tenant mới bị ảnh hưởng hoặc burn rate SLO rất cao có thể nâng mức phản ứng.
- **Thời hạn:** sự cố gần thời điểm chốt sổ, thanh toán hoặc SLA quan trọng có thể cần priority cao hơn dù severity chưa đổi.
- **Khả năng phục hồi:** nếu không có rollback, failover hoặc biện pháp giảm thiểu an toàn, cần điều phối sớm hơn.

Không cộng điểm cơ học rồi lấy trung bình các yếu tố. Một yếu tố có hậu quả nghiêm trọng như dữ liệu sai hoặc rủi ro bảo mật có thể chi phối quyết định dù các yếu tố khác thấp. Ghi rõ lý do khi nâng/hạ so với mức ma trận ban đầu.

## 6. Định nghĩa P1–P4 và phản ứng tương ứng

Một chính sách tham khảo:

| Severity | Tiêu chí điển hình | Phản ứng vận hành | Kênh xử lý |
|---|---|---|---|
| **P1 – Critical** | Tác động Critical; hoặc Major trên phạm vi rộng; mất/sai dữ liệu, rủi ro bảo mật/an toàn nghiêm trọng | Page ngay, chỉ định incident commander khi cần, bắt đầu giảm thiểu và cập nhật theo nhịp sự cố | On-call 24/7, incident channel/bridge |
| **P2 – High** | Major trong phạm vi giới hạn; Moderate diện rộng; xu hướng có thể nhanh chóng trở thành P1 | Đội trực ưu tiên xử lý trong ca trực, đánh giá phạm vi và theo dõi escalation | On-call hoặc hàng đợi ưu tiên cao |
| **P3 – Medium** | Moderate có giới hạn hoặc Minor diện rộng nhưng có workaround | Tạo ticket có owner và hạn xử lý; theo dõi trong giờ làm việc | Ticket/nhóm vận hành |
| **P4 – Low/Info** | Minor, không có tác động đáng kể hoặc chỉ là tín hiệu cần quan sát | Ghi nhận, dashboard hoặc backlog cải thiện; không page | Dashboard/log/ticket thường |

Thời hạn ACK và xử lý phải được quy định riêng theo chính sách trực. Không mặc định các nhãn P1–P4 có cùng ý nghĩa giữa mọi tổ chức. Hãy ghi rõ P1/P2 nào cần page ngoài giờ và ai chịu trách nhiệm nhận cảnh báo.

## 7. Phân biệt severity với priority khi xếp hàng công việc

Sau khi phân loại severity, xác định priority để chọn thứ tự xử lý. Có thể cân nhắc:

1. Severity và số người dùng/giao dịch đang bị ảnh hưởng.
2. Thời hạn nghiệp vụ hoặc SLA sắp bị vi phạm.
3. Tốc độ sự cố lan rộng và khả năng tiêu thụ error budget.
4. Dependency: sự cố có thể làm nhiều dịch vụ khác suy giảm không.
5. Effort và độ an toàn của biện pháp giảm thiểu.

Ví dụ:

| Công việc | Severity | Priority có thể chọn | Lý do |
|---|---|---|---|
| Thanh toán ghi nhận trùng giao dịch ở một nhóm nhỏ tenant | P1 | P1 ngay | Rủi ro dữ liệu/tài chính khó đảo ngược dù phạm vi nhỏ |
| Search chậm trên toàn hệ thống nhưng có cache fallback và SLO chính vẫn đạt | P3 | P2 nếu sắp có sự kiện nghiệp vụ lớn | Phạm vi rộng nhưng tác động đã được giảm; deadline làm tăng urgency |
| Một replica restart nhưng dịch vụ khỏe và có đủ capacity dự phòng | P4 | P4 | Không có tác động người dùng, tiếp tục quan sát |
| Backlog xử lý hóa đơn sẽ trễ hạn gửi trong 30 phút | P2 | P1/P2 tùy nghĩa vụ và khả năng xử lý | Deadline gần có thể khiến việc xử lý cần được đẩy lên trước |

Priority có thể thay đổi khi deadline hoặc nguồn lực thay đổi. Severity chỉ thay đổi khi bằng chứng về tác động hoặc rủi ro thay đổi; không nâng/hạ severity đơn thuần để điều chỉnh thứ tự backlog.

## 8. Ví dụ áp dụng ma trận

### Ví dụ A: Checkout ngừng hoạt động ở nhiều vùng

Người dùng không thể hoàn tất thanh toán tại ba vùng; tỷ lệ request lỗi tăng nhanh, không có phương án thay thế và burn rate SLO rất cao. Mức tác động Critical, phạm vi rộng: phân loại P1. Page đội Commerce On-call, mở incident và kiểm tra rollback/failover.

### Ví dụ B: Một tenant không thể xuất báo cáo quan trọng

Chức năng báo cáo của một tenant enterprise bị lỗi, nhưng dữ liệu nguồn còn nguyên và có thể chạy lại an toàn vào ngày hôm sau. Tác động Moderate hoặc Major tùy deadline hợp đồng; phạm vi nhỏ. Thường là P2 hoặc P3 theo mức độ quan trọng và thời hạn, không tự động P1 chỉ vì tenant có giá trị cao.

### Ví dụ C: Một vùng mất chức năng đăng nhập

Một vùng không thể đăng nhập, nhưng người dùng có thể chuyển sang vùng khác mà không mất phiên hoặc dữ liệu. Tác động Major, phạm vi giới hạn: thường P2. Nếu failover không hoạt động, số người dùng tăng nhanh hoặc vùng đó phục vụ toàn bộ nhóm người dùng quan trọng, nâng lên P1.

### Ví dụ D: CPU cao nhưng trải nghiệm vẫn tốt

CPU một node đạt 95%, nhưng request success rate, latency và capacity dự phòng vẫn trong giới hạn. Đây là tín hiệu hạ tầng có thể cần theo dõi, chưa có tác động người dùng: P4. Nếu capacity cạn nhanh và sắp làm gián đoạn dịch vụ, đánh giá lại mức độ theo rủi ro sắp xảy ra.

### Ví dụ E: Sai lệch dữ liệu trong một nhóm nhỏ giao dịch

Một số giao dịch được ghi nhận sai trạng thái. Dù tỷ lệ thấp và chỉ ảnh hưởng một nhóm nhỏ, hậu quả dữ liệu/tài chính có thể khó đảo ngược: phân loại P1 cho tới khi được khoanh vùng và ngăn phát sinh thêm. Việc khắc phục có thể cần quy trình đối soát riêng sau khi đã chặn lỗi.

## 9. Xử lý khi chưa đủ dữ liệu

Không phải lúc nào hệ thống cũng đo được số người dùng duy nhất hoặc phạm vi đầy đủ. Trong tình huống thiếu dữ liệu:

- Nêu rõ điều đã biết: service, endpoint, vùng, tỷ lệ lỗi, số giao dịch hoặc thời gian kéo dài.
- Ghi rõ phần chưa biết: số tenant, người dùng duy nhất, mức độ lan rộng hoặc nguyên nhân.
- Dùng tín hiệu thay thế như synthetic check, gateway metrics, business event và phản hồi hỗ trợ khách hàng.
- Đặt thời điểm đánh giá lại và người chịu trách nhiệm cập nhật severity.
- Nếu có dấu hiệu rủi ro dữ liệu, bảo mật hoặc chức năng cốt lõi, chọn mức tạm thời đủ bảo vệ người dùng trong khi xác minh.

Không mặc định “không có dữ liệu” nghĩa là “không có người dùng bị ảnh hưởng”. Cũng không giữ P1 vô thời hạn chỉ vì thiếu telemetry; cần có hành động cụ thể để thu thập bằng chứng và xem xét lại theo thời hạn.

## 10. Quy trình sử dụng ma trận trong vận hành

Khi một alert firing hoặc có báo cáo sự cố, người trực có thể áp dụng trình tự sau:

1. **Xác định triệu chứng:** alert nào firing, SLI nào vi phạm, thời điểm bắt đầu và tín hiệu có đáng tin cậy không.
2. **Xác định người dùng/luồng:** dịch vụ, vùng, endpoint, tenant hoặc hành vi nghiệp vụ nào bị ảnh hưởng.
3. **Đo mức độ và phạm vi:** số lượng, tỷ lệ, duration, trend, data integrity và khả năng workaround.
4. **Tra ma trận:** chọn mức ban đầu từ impact × reach.
5. **Áp dụng yếu tố điều chỉnh:** chức năng cốt lõi, rủi ro không thể đảo ngược, deadline và xu hướng lan rộng.
6. **Chọn priority và route:** page hoặc ticket tới đúng owner, đặt thời hạn ACK và escalation.
7. **Ghi lý do:** lưu bằng chứng, giả định, phần chưa biết và lý do nâng/hạ severity.
8. **Đánh giá lại:** cập nhật khi phạm vi, mức tác động hoặc khả năng phục hồi thay đổi; thông báo cho các đội nhận cảnh báo.

Severity cần được đánh giá lại trong suốt incident. Một lỗi ban đầu P2 có thể trở thành P1 khi lan rộng; một lỗi P1 có thể được hạ xuống khi đã có workaround an toàn và tác động được kiểm soát. Ghi lại thời điểm và bằng chứng của mỗi lần thay đổi để timeline nhất quán.

## 11. Mẫu ghi nhận quyết định severity

Có thể dùng mẫu sau trong incident hoặc ticket:

```text
Service:
Environment / region:
Observed symptom:
Affected user journey:
Affected users / tenants / transactions:
Scope and denominator:
Impact level: Critical / Major / Moderate / Minor
Reach: Wide / Limited / Small / Unknown
Workaround:
Data integrity / security risk:
Duration and trend:
Initial matrix result: P1 / P2 / P3 / P4
Severity adjustment and reason:
Final severity:
Priority / response deadline:
Owner / on-call route:
Next reassessment time:
Evidence links:
```

Mẫu này giúp các ca trực khác nhau đưa ra quyết định có thể giải thích và kiểm tra lại. Không cần điền số người dùng nếu chưa có nguồn dữ liệu đáng tin cậy; hãy ghi `Unknown` và giao người xác minh.

## 12. Kiểm tra chất lượng ma trận

Trước khi áp dụng rộng rãi, hãy rà soát:

- [ ] Mỗi mức tác động có mô tả theo kết quả người dùng, không chỉ theo metric kỹ thuật.
- [ ] Ma trận xét cả mức độ ảnh hưởng và phạm vi người dùng/luồng.
- [ ] Có quy tắc riêng cho dữ liệu sai/mất, bảo mật và chức năng cốt lõi.
- [ ] Workaround chỉ được tính khi an toàn và thực sự dùng được.
- [ ] Tỷ lệ và số lượng dùng cùng mẫu số, bộ lọc và cửa sổ thời gian.
- [ ] Severity được tách khỏi priority và thời hạn xử lý.
- [ ] Mỗi mức có route, thời hạn ACK và escalation rõ ràng.
- [ ] Có cách ghi nhận dữ liệu chưa biết và thời điểm đánh giá lại.
- [ ] Có ví dụ thực tế để các đội hiệu chỉnh ngưỡng theo sản phẩm và SLO.
- [ ] Quyết định nâng/hạ severity có bằng chứng và được lưu trong incident timeline.

Sau khi vận hành, so sánh quyết định severity giữa các đội, tỷ lệ page P1/P2, số lần phân loại sai, thời gian ACK và mức độ tác động thực tế. Nếu các đội thường bất đồng, hãy làm rõ định nghĩa Critical/Major, ngưỡng phạm vi và ví dụ về workaround. Nếu nhiều P1 không cần hành động khẩn cấp, kiểm tra cách đánh giá tác động; nếu sự cố ảnh hưởng nghiêm trọng lại thường bị xếp P3/P4, cần cải thiện tín hiệu và quy tắc nâng mức.

Một ma trận severity hữu ích phải giúp người trực trả lời được: người dùng đang mất khả năng làm gì, mức thiệt hại đến đâu, phạm vi nào bị ảnh hưởng và cần phản ứng nhanh tới mức nào. Khi dựa trên bằng chứng và được hiệu chỉnh theo từng dịch vụ, ma trận sẽ tạo ra quyết định nhất quán và giúp đội vận hành ưu tiên đúng những sự cố đe dọa trải nghiệm người dùng.
