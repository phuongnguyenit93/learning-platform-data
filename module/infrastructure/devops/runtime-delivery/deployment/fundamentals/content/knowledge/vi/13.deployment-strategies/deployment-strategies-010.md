# Phân biệt thử nghiệm A/B với cơ chế triển khai phiên bản

Thử nghiệm A/B và triển khai phiên bản đều có thể đưa hai trải nghiệm hoặc hai biến thể ứng dụng đến người dùng cùng một thời điểm. Tuy nhiên, chúng trả lời hai câu hỏi khác nhau. Triển khai phiên bản là hoạt động vận hành nhằm đưa artifact mới vào môi trường đích một cách an toàn. Thử nghiệm A/B là phương pháp thực nghiệm nhằm đo xem một thay đổi có tạo ra kết quả tốt hơn hay không.

Nếu xem hai hoạt động này là một, nhóm có thể kết luận sai rằng phiên bản mới tốt hơn chỉ vì rollout không phát sinh lỗi kỹ thuật, hoặc triển khai toàn bộ ứng dụng chỉ vì một nhóm người dùng trong thử nghiệm có chỉ số tốt. Cần tách rõ mục tiêu phát hành, cơ chế phân phối và phương pháp đo lường, sau đó phối hợp chúng trong cùng quy trình khi phù hợp.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này giúp lựa chọn chiến lược triển khai, kiểm soát phạm vi ảnh hưởng và xác minh kết quả sau phát hành. Nhóm vận hành chịu trách nhiệm đưa phiên bản đến môi trường đích; nhóm sản phẩm và phân tích chịu trách nhiệm thiết kế thử nghiệm, xác định chỉ số và diễn giải kết quả. Hai nhóm phối hợp để thay đổi được phát hành an toàn và tạo ra bằng chứng đáng tin cậy.

## 1. Thử nghiệm A/B là gì?

Thử nghiệm A/B (A/B testing) là một dạng thử nghiệm có đối chứng. Người tham gia được phân ngẫu nhiên vào ít nhất hai nhóm:

- **Nhóm đối chứng (control):** tiếp tục nhận trải nghiệm hiện tại hoặc biến thể chuẩn.
- **Nhóm thử nghiệm (treatment):** nhận trải nghiệm có thay đổi cần đánh giá.

Sau khi các nhóm được tiếp xúc với trải nghiệm tương ứng, nhóm phân tích so sánh các chỉ số đã xác định trước, chẳng hạn tỷ lệ hoàn tất đăng ký, tỷ lệ mua hàng, thời gian hoàn thành tác vụ, tỷ lệ lỗi hoặc mức độ tương tác.

Ví dụ, một trang thanh toán có thể thử hai cách bố trí nút xác nhận. Nhóm A nhìn thấy thiết kế hiện tại; nhóm B nhìn thấy thiết kế mới. Nếu nhóm B có tỷ lệ hoàn tất thanh toán cao hơn và các chỉ số bảo vệ vẫn trong ngưỡng, nhóm sản phẩm có thêm bằng chứng để quyết định có áp dụng thiết kế mới rộng rãi hay không.

Điểm cốt lõi là **phân nhóm có kiểm soát và so sánh kết quả**. Việc chỉ chia traffic thành hai nhóm nhưng không có giả thuyết, không ghi nhận ai đã được tiếp xúc với biến thể nào hoặc không xác định chỉ số chính thì chưa tạo thành một thử nghiệm A/B đáng tin cậy.

## 2. Triển khai phiên bản là gì?

Triển khai phiên bản (version deployment/release) là quá trình đưa một artifact, cấu hình hoặc thay đổi ứng dụng đến môi trường đích. Mục tiêu là thay đổi trạng thái hệ thống theo cách có thể kiểm soát, theo dõi và khôi phục.

Các câu hỏi chính của triển khai gồm:

- Artifact nào sẽ được phát hành?
- Phiên bản mới được đưa đến môi trường nào?
- Bao nhiêu instance hoặc bao nhiêu traffic được chuyển sang phiên bản mới?
- Readiness, health check và smoke test có đạt không?
- Hệ thống có đủ capacity để chạy song song phiên bản cũ và mới không?
- Khi phát hiện lỗi, cần dừng rollout, chuyển traffic hay rollback?
- Phiên bản đang phục vụ có thể được nhận diện và tái tạo không?

Các chiến lược như rolling update, blue-green và canary giúp quản lý cách thay thế phiên bản. Chúng tập trung vào rủi ro vận hành, khả năng sẵn sàng, lỗi kỹ thuật và tác động của việc chuyển đổi.

## 3. A/B testing và deployment khác nhau ở đâu?

| Tiêu chí | Thử nghiệm A/B | Triển khai phiên bản |
|---|---|---|
| Mục tiêu | Đo tác động của thay đổi lên hành vi hoặc kết quả nghiệp vụ | Đưa artifact/cấu hình mới vào môi trường một cách an toàn |
| Câu hỏi | Biến thể nào tạo kết quả tốt hơn? | Phiên bản mới có thể vận hành ổn định không? |
| Đơn vị phân nhóm | Thường là người dùng, tài khoản, tenant hoặc phiên theo thiết kế thử nghiệm | Có thể là instance, pod, vùng traffic, nhóm thiết bị hoặc môi trường |
| Cơ chế phân phối | Randomization và assignment ổn định | Scheduler, release controller, load balancer, deployment pipeline |
| Chỉ số chính | Conversion, retention, doanh thu, mức hoàn thành tác vụ hoặc metric sản phẩm | Error rate, latency, readiness, restart, capacity và metric vận hành |
| Điều kiện kết thúc | Đạt cỡ mẫu/thời lượng và quy tắc phân tích đã định | Rollout hoàn tất hoặc dừng/rollback theo tiêu chí sức khỏe |
| Kết quả | Bằng chứng về tác động của trải nghiệm | Trạng thái phát hành và phiên bản đang chạy |
| Quyết định | Giữ, sửa hoặc loại bỏ biến thể dựa trên dữ liệu | Tiếp tục rollout, dừng hoặc khôi phục phiên bản |

Một phiên bản mới có thể triển khai thành công nhưng không cải thiện kết quả sản phẩm. Ngược lại, một biến thể có thể cải thiện conversion trong thử nghiệm nhưng chưa đủ an toàn để phát hành rộng vì có lỗi hiệu năng hoặc rủi ro dữ liệu.

## 4. Phân biệt A/B testing, canary, blue-green và feature flag

Các cơ chế này có thể dùng chung một hệ thống phân phối traffic, nhưng mục tiêu và cách đánh giá khác nhau.

| Cơ chế | Mục đích | Cách chia nhóm | Bằng chứng cần quan sát |
|---|---|---|---|
| A/B testing | Đo tác động của trải nghiệm | Phân nhóm ngẫu nhiên, ổn định theo đơn vị thử nghiệm | Metric sản phẩm, thống kê và guardrail |
| Canary release | Giảm rủi ro khi đưa phiên bản mới vào phục vụ | Một tỷ lệ nhỏ traffic hoặc một nhóm instance nhận phiên bản mới | Error rate, latency, saturation, log và SLO |
| Blue-green deployment | Chuẩn bị môi trường mới song song rồi chuyển traffic | Chuyển giữa hai môi trường/revision | Readiness, smoke test, routing và khả năng rollback |
| Rolling update | Thay instance cũ bằng instance mới theo từng đợt | Phân phối theo replica hoặc batch | Availability, capacity và tiến độ rollout |
| Feature flag | Bật/tắt chức năng theo điều kiện | Người dùng, tenant, nhóm hoặc tỷ lệ được cấu hình | Trạng thái bật/tắt, metric và audit log |

Canary release không tự động là A/B test. Nếu 5% traffic được gửi đến phiên bản mới để kiểm tra lỗi và độ trễ, đó là canary. Muốn kết luận phiên bản mới cải thiện hành vi người dùng, cần thiết kế đối chứng, randomization, ghi nhận exposure và phân tích thống kê phù hợp.

Feature flag cũng không phải một thử nghiệm. Flag là cơ chế kiểm soát hành vi tại runtime. Nó có thể bật tính năng cho một nhóm thử nghiệm, nhưng chỉ trở thành một phần của A/B test khi nhóm có thiết kế thử nghiệm và quy tắc đo lường rõ ràng.

## 5. Có thể dùng deployment version để chạy A/B test không?

Có. Hai nhóm có thể nhận hai phiên bản artifact khác nhau, hoặc cùng một artifact nhưng được cấu hình để hiển thị hai biến thể khác nhau. Cách chọn phụ thuộc loại thay đổi.

**Dùng cùng artifact với feature flag** phù hợp khi:

- Logic của cả hai biến thể có thể nằm trong cùng một bản build.
- Có thể bật/tắt hành vi bằng cấu hình runtime.
- Muốn giảm số lượng artifact và đơn giản hóa việc phát hành.
- Cần thay đổi tỷ lệ nhóm mà không phải build hoặc deploy lại.

**Dùng hai artifact hoặc hai phiên bản** phù hợp khi:

- Thay đổi liên quan runtime, dependency hoặc cấu trúc ứng dụng.
- Hai biến thể cần code khác nhau sâu.
- Cần thử nghiệm tương thích hoặc hiệu năng của hai implementation.
- Nền tảng có thể định tuyến ổn định theo người dùng và quản lý hai revision độc lập.

Dù chọn cách nào, phải bảo đảm nhóm đối chứng và nhóm thử nghiệm chỉ khác nhau ở yếu tố được nghiên cứu trong phạm vi có thể kiểm soát. Nếu một nhóm chạy phiên bản mới với nhiều thay đổi không liên quan, nhóm phân tích khó xác định thay đổi nào tạo ra kết quả.

## 6. Thiết kế thử nghiệm trước khi phân phối traffic

Một thử nghiệm A/B nên bắt đầu bằng câu hỏi có thể kiểm chứng, không bắt đầu bằng việc bật một tỷ lệ traffic tùy ý.

Một bản thiết kế nên xác định:

1. **Vấn đề:** người dùng hoặc quy trình đang gặp vấn đề gì?
2. **Giả thuyết:** thay đổi nào được kỳ vọng sẽ tạo tác động và vì sao?
3. **Đối tượng:** người dùng, tài khoản, tenant, thiết bị hoặc khu vực nào đủ điều kiện tham gia?
4. **Đơn vị randomization:** phân nhóm theo user, account, session hay một đơn vị khác?
5. **Biến thể:** control và treatment khác nhau ở điểm nào?
6. **Metric chính:** chỉ số nào dùng để đánh giá giả thuyết?
7. **Guardrail:** chỉ số nào phải không xấu đi quá ngưỡng?
8. **Cỡ mẫu và thời lượng:** cần bao nhiêu đơn vị tham gia và chạy trong bao lâu?
9. **Quy tắc phân tích:** phương pháp thống kê, cách xử lý dữ liệu thiếu và điều kiện dừng.
10. **Quy tắc quyết định:** kết quả nào dẫn đến rollout, tiếp tục thử nghiệm hoặc loại bỏ thay đổi?

Ví dụ giả thuyết: “Rút gọn biểu mẫu thanh toán từ năm trường xuống ba trường sẽ tăng tỷ lệ hoàn tất thanh toán mà không làm tăng tỷ lệ giao dịch lỗi hoặc yêu cầu hỗ trợ.” Metric chính có thể là tỷ lệ hoàn tất thanh toán trên số người dùng đủ điều kiện; guardrail có thể là tỷ lệ thanh toán thất bại, thời gian xử lý và tỷ lệ yêu cầu hỗ trợ.

Việc ghi trước giả thuyết và quy tắc phân tích giúp giảm nguy cơ chọn metric có lợi sau khi đã nhìn thấy dữ liệu.

## 7. Randomization và assignment ổn định

Randomization giúp giảm sai lệch có hệ thống giữa các nhóm. Tuy nhiên, phân nhóm cần ổn định trong suốt thử nghiệm.

Nếu người dùng được phân nhóm theo từng request, cùng một người có thể thấy giao diện A ở request đầu và B ở request tiếp theo. Điều này gây nhiễu trải nghiệm, làm thay đổi hành vi và khiến việc gán kết quả cho một biến thể trở nên khó khăn.

Thông thường nên chọn một đơn vị phân nhóm phù hợp:

- **User-level:** cùng một người dùng luôn thuộc một nhóm trên các thiết bị hoặc phiên đã nhận diện.
- **Account/tenant-level:** phù hợp với sản phẩm B2B, nơi nhiều người dùng trong cùng tổ chức chia sẻ cấu hình hoặc dữ liệu.
- **Session-level:** phù hợp với trải nghiệm ngắn, không có tác động kéo dài qua phiên; cần tránh nếu người dùng thường xuyên mở nhiều session.
- **Device-level:** dùng khi trải nghiệm và dữ liệu gắn với thiết bị, nhưng cần cân nhắc một người dùng có nhiều thiết bị.

Có thể dùng hash ổn định của experiment ID và subject ID để xác định bucket. Cùng một subject trong cùng thử nghiệm phải nhận cùng assignment, trừ khi có quy tắc tái phân nhóm được thiết kế trước.

Ví dụ pseudocode:

~~~python
def assign_variant(experiment_id, subject_id):
    bucket = stable_hash(experiment_id + ":" + subject_id) % 10000

    if bucket < 5000:
        return "control"
    return "treatment"
~~~

Ví dụ chia 50/50 chỉ minh họa cơ chế assignment. Tỷ lệ thực tế phụ thuộc mục tiêu, rủi ro và thiết kế thử nghiệm. Hash cần ổn định, không dùng dữ liệu nhạy cảm trực tiếp làm seed dễ đoán, và phải quản lý phiên bản thuật toán assignment để kết quả có thể tái tạo.

## 8. Ghi nhận exposure và metric đúng cách

Một lỗi thường gặp là ghi nhận người dùng được gán vào treatment như thể họ đã thực sự nhìn thấy biến thể. Assignment và exposure là hai sự kiện khác nhau.

- **Assignment:** hệ thống quyết định subject thuộc nhóm nào.
- **Exposure:** subject thực sự được hiển thị hoặc sử dụng biến thể theo định nghĩa của thử nghiệm.
- **Outcome:** hành động hoặc kết quả được đo sau exposure.

Ví dụ, người dùng được gán vào treatment nhưng không mở trang thanh toán. Nếu metric là tỷ lệ hoàn tất thanh toán sau khi xem trang, hệ thống cần định nghĩa mẫu số là người được gán, người mở trang hay người bắt đầu thanh toán. Quy tắc này ảnh hưởng cách diễn giải kết quả.

Một event exposure nên có các trường tối thiểu:

- Experiment ID và version.
- Subject ID đã được bảo vệ hoặc pseudonymized.
- Variant assignment.
- Timestamp.
- Surface hoặc feature được hiển thị.
- Release/artifact version.
- Context cần thiết cho phân tích, chẳng hạn platform hoặc locale nếu đã được định nghĩa trước.

Metric cần có định nghĩa rõ ràng về tử số, mẫu số, cửa sổ attribution và cách loại dữ liệu trùng. Nếu frontend ghi exposure nhưng backend xử lý nghiệp vụ ở phiên bản khác, cần nối dữ liệu qua correlation ID hoặc experiment context để tránh phân loại sai.

## 9. Chọn metric chính và guardrail

Metric chính là chỉ số được dùng để trả lời giả thuyết. Chỉ nên có một metric chính hoặc một nhóm rất nhỏ đã được xác định trước. Quá nhiều metric chính làm tăng nguy cơ tìm được một kết quả có vẻ tích cực do ngẫu nhiên.

Các metric sản phẩm có thể gồm:

- Tỷ lệ đăng ký hoặc hoàn tất onboarding.
- Tỷ lệ thêm sản phẩm vào giỏ và hoàn tất mua hàng.
- Doanh thu hoặc giá trị đơn hàng trên mỗi subject đủ điều kiện.
- Tỷ lệ quay lại hoặc retention theo cửa sổ thời gian.
- Tỷ lệ hoàn thành một workflow.
- Thời gian cần để hoàn thành tác vụ.

Guardrail bảo vệ chất lượng và độ an toàn:

- Error rate và tỷ lệ request thất bại.
- Latency p95/p99.
- Tỷ lệ thanh toán lỗi hoặc giao dịch bị hoàn tiền.
- Tỷ lệ hủy, khiếu nại hoặc liên hệ hỗ trợ.
- Mức sử dụng CPU, memory và database connections.
- Tỷ lệ mất dữ liệu, message trùng hoặc thao tác nghiệp vụ không nhất quán.

Một biến thể tăng conversion nhưng làm tăng đáng kể thanh toán lỗi có thể không phải cải tiến. Quyết định cần xem metric chính cùng guardrail, không chỉ nhìn vào một con số thuận lợi.

## 10. Cỡ mẫu, thời lượng và ý nghĩa thống kê

Kết quả A/B chịu ảnh hưởng của biến động ngẫu nhiên. Một chênh lệch quan sát được chưa chắc phản ánh tác động thật. Trước khi chạy, cần ước lượng:

- Baseline của metric chính.
- Mức thay đổi nhỏ nhất có ý nghĩa thực tiễn (minimum detectable effect, MDE).
- Mức ý nghĩa thống kê (alpha).
- Statistical power mong muốn.
- Cỡ mẫu cần thiết cho mỗi nhóm.
- Thời gian để bao phủ chu kỳ hành vi, ngày trong tuần hoặc chu kỳ kinh doanh.

Không nên dừng thử nghiệm ngay khi dashboard hiển thị p-value nhỏ hơn ngưỡng mong muốn nếu thiết kế dùng kiểm định cố định. Việc xem kết quả liên tục và dừng ngay khi có ý nghĩa có thể làm tăng false positive. Nếu cần phân tích tuần tự hoặc dừng sớm, hãy dùng phương pháp được thiết kế cho việc đó và xác định quy tắc trước.

Cần xem cả effect size và confidence interval. Một kết quả có ý nghĩa thống kê nhưng tác động rất nhỏ có thể không đáng để triển khai nếu chi phí, độ phức tạp hoặc rủi ro vận hành lớn. Một kết quả chưa có ý nghĩa thống kê cũng không chứng minh hai biến thể hoàn toàn giống nhau; khoảng tin cậy có thể còn rộng vì cỡ mẫu chưa đủ.

## 11. Kiểm tra sample ratio mismatch và sai lệch phân nhóm

Nếu thiết kế phân nhóm 50/50 nhưng dữ liệu thực tế cho thấy 70/30, cần điều tra trước khi diễn giải kết quả. Hiện tượng này thường được gọi là sample ratio mismatch (SRM).

Nguyên nhân có thể gồm:

- Một nhánh assignment bị lỗi hoặc timeout.
- Một biến thể không tải được trên một số nền tảng.
- Exposure event chỉ được ghi ở một nhóm.
- Subject ID thay đổi giữa các request hoặc thiết bị.
- Một số người dùng bị loại khỏi dữ liệu sau khi phân nhóm.
- Điều kiện eligibility được áp dụng khác nhau giữa các nhóm.
- Pipeline dữ liệu làm mất event hoặc loại bản ghi không đồng nhất.

Cần kiểm tra tỷ lệ assignment và exposure, log lỗi, phân bố platform/locale và quy tắc eligibility. Không nên chỉ cân lại dữ liệu bằng trọng số rồi bỏ qua nguyên nhân gốc. SRM có thể chỉ ra lỗi sản phẩm hoặc instrumentation làm kết quả thử nghiệm không đáng tin.

## 12. Phối hợp A/B test với canary và rollout

Một quy trình an toàn có thể dùng nhiều lớp:

1. Build artifact bất biến và chạy test tự động.
2. Triển khai vào staging, kiểm tra chức năng và tích hợp.
3. Dùng canary để đưa phiên bản mới đến một tỷ lệ nhỏ traffic, kiểm tra error rate, latency và saturation.
4. Khi phiên bản ổn định về mặt vận hành, mở thử nghiệm A/B với assignment ngẫu nhiên và metric đã định nghĩa.
5. Theo dõi guardrail trong suốt thử nghiệm.
6. Kết thúc thử nghiệm theo quy tắc thống kê đã định.
7. Nếu treatment thắng và guardrail đạt, tăng rollout hoặc bật tính năng rộng hơn.
8. Nếu treatment không đạt, tắt flag hoặc giữ control; nếu lỗi kỹ thuật xuất hiện, rollback artifact hoặc dừng rollout.

Canary thường đánh giá liệu phiên bản có an toàn để chạy dưới tải thực tế hay không. A/B test đánh giá tác động của một thay đổi lên outcome. Có thể chạy A/B trên một bản phát hành đã ổn định; cũng có thể thử nghiệm trên hai phiên bản khác nhau nếu assignment, routing và dữ liệu được kiểm soát.

Không nên trộn canary và A/B thành một quyết định duy nhất. Một canary 5% có thể quá nhỏ hoặc không được randomize theo subject để làm thử nghiệm sản phẩm. Ngược lại, A/B 50/50 không nên được dùng thay cho rollout có kiểm soát khi phiên bản mới chưa được kiểm chứng về khả năng vận hành.

## 13. Feature flag và cách dừng thử nghiệm

Feature flag cho phép bật/tắt chức năng mà không nhất thiết phải triển khai artifact mới. Nó có thể hỗ trợ:

- Bật tính năng cho nội bộ trước.
- Giới hạn theo tenant hoặc nhóm người dùng.
- Chia traffic theo tỷ lệ.
- Dừng treatment nhanh khi guardrail xấu đi.
- Tách thời điểm deploy code khỏi thời điểm bật trải nghiệm.

Flag cần có owner, mô tả, ngày tạo, trạng thái, nhóm được phép truy cập và kế hoạch loại bỏ. Flag thử nghiệm nên có experiment ID và assignment logic rõ ràng. Nếu flag bị thay đổi giữa thử nghiệm, cần ghi lại thay đổi và quyết định cách xử lý dữ liệu bị ảnh hưởng.

Có hai kiểu dừng khác nhau:

- **Dừng treatment:** tắt biến thể thử nghiệm và đưa subject về control hoặc trạng thái an toàn đã định nghĩa.
- **Rollback artifact:** triển khai lại phiên bản ứng dụng ổn định khi có lỗi trong code, dependency hoặc runtime.

Tắt flag không luôn đủ nếu lỗi nằm ở schema, migration hoặc logic dùng chung đã được triển khai. Tương tự, rollback artifact không tự xóa tác động nghiệp vụ đã phát sinh. Cần xác định trước phương án an toàn cho từng lớp thay đổi.

## 14. Các rủi ro khi chạy thử nghiệm trên phiên bản khác nhau

Khi A và B chạy trên hai artifact khác nhau, cần bảo đảm sự khác biệt giữa nhóm chỉ nằm trong phạm vi thử nghiệm. Một số rủi ro:

- Hai artifact có dependency hoặc cấu hình khác ngoài thay đổi được nghiên cứu.
- Một nhóm nhận bug fix khác nhóm còn lại.
- Database schema chỉ tương thích với một phiên bản.
- Cache hoặc session được ghi bởi một phiên bản nhưng đọc bởi phiên bản kia không đúng.
- Load balancer phân nhóm theo request thay vì theo subject.
- Một subject đổi nhóm khi reconnect hoặc đăng nhập trên thiết bị khác.
- Traffic và tải không cân bằng khiến latency khác nhau vì nguyên nhân hạ tầng.
- Rollback hoặc deploy mới làm thay đổi assignment giữa chừng.

Cách giảm rủi ro là dùng artifact được nhận diện bằng digest, giữ control và treatment tương thích với schema dùng chung, cố định assignment theo subject và ghi release version vào event. Nếu có thay đổi hạ tầng ảnh hưởng một nhóm nhiều hơn nhóm còn lại, cần ghi nhận và xem xét trong phân tích.

## 15. Ví dụ: thử nghiệm hai thiết kế thanh toán

Giả sử nhóm sản phẩm muốn kiểm tra xem biểu mẫu thanh toán ba bước có cải thiện tỷ lệ hoàn tất so với biểu mẫu một trang hiện tại hay không.

**Thiết kế:**

- Control: biểu mẫu hiện tại.
- Treatment: biểu mẫu ba bước.
- Đơn vị phân nhóm: user ID đã đăng nhập; với khách chưa đăng nhập, dùng experiment ID kết hợp anonymous ID ổn định và hợp nhất theo quy tắc đã định.
- Tỷ lệ phân nhóm: 50/50.
- Metric chính: tỷ lệ hoàn tất thanh toán trên số người dùng đủ điều kiện đã bắt đầu quy trình.
- Guardrail: tỷ lệ thanh toán lỗi, thời gian hoàn tất, tỷ lệ bỏ giữa bước và số yêu cầu hỗ trợ.
- Thời lượng: được xác định trước dựa trên baseline, MDE, cỡ mẫu và chu kỳ giao dịch.

**Triển khai:**

1. Build artifact chứa cả hai luồng, kiểm thử trên staging.
2. Phát hành artifact bằng canary nhỏ và xác minh error rate, latency cùng khả năng tương thích database.
3. Khi canary đạt tiêu chí, bật feature flag cho experiment.
4. Assignment service gán user ổn định vào control hoặc treatment.
5. Hệ thống ghi assignment, exposure và outcome theo experiment ID.
6. Dashboard theo dõi SRM, metric chính và guardrail.
7. Kết thúc thử nghiệm theo kế hoạch phân tích.
8. Nếu treatment có tác động tích cực và guardrail đạt, tăng tỷ lệ rollout; nếu không, giữ control và lên kế hoạch điều chỉnh.

Nếu canary phát hiện lỗi thanh toán, nhóm dừng rollout hoặc tắt tính năng ngay theo runbook. Không cần chờ thử nghiệm A/B đạt cỡ mẫu để xử lý lỗi vận hành.

## 16. Những lỗi diễn giải thường gặp

**Nhầm canary với A/B test:** canary đo mức an toàn của phiên bản mới; không tự chứng minh tác động nhân quả lên hành vi người dùng.

**Phân nhóm theo từng request:** cùng một người có thể nhận nhiều biến thể, gây nhiễu và làm sai đơn vị phân tích.

**Không ghi exposure:** không biết subject có thực sự thấy biến thể hay không.

**Thay metric sau khi xem kết quả:** tăng nguy cơ chọn ngẫu nhiên một chỉ số có lợi.

**Dừng thử nghiệm khi thấy kết quả thuận lợi đầu tiên:** có thể làm tăng false positive nếu không dùng phương pháp sequential phù hợp.

**Bỏ qua guardrail:** conversion tăng nhưng lỗi, latency hoặc khiếu nại cũng tăng.

**Không kiểm tra SRM:** phân nhóm hoặc instrumentation có thể đã sai nhưng kết quả vẫn được báo cáo.

**Triển khai đồng thời nhiều thay đổi:** không thể quy tác động quan sát được cho một biến thể cụ thể.

**Không cố định assignment:** người dùng đổi nhóm trong thời gian thử nghiệm.

**Không lưu release version:** khó tái tạo bối cảnh code và cấu hình đã tạo ra dữ liệu.

## 17. Checklist trước khi bật A/B test

Về thiết kế:

- [ ] Có vấn đề và giả thuyết cụ thể.
- [ ] Đã xác định control, treatment và điểm khác biệt.
- [ ] Đã chọn đơn vị randomization phù hợp.
- [ ] Assignment ổn định qua các request và phiên.
- [ ] Metric chính và guardrail được định nghĩa trước.
- [ ] Đã ước lượng baseline, MDE, power, alpha và cỡ mẫu.
- [ ] Có thời lượng và quy tắc dừng/phân tích rõ ràng.
- [ ] Có quy tắc xử lý subject không đủ điều kiện và dữ liệu thiếu.

Về kỹ thuật:

- [ ] Artifact và release version được nhận diện.
- [ ] Hai biến thể tương thích với schema và dịch vụ phụ trợ.
- [ ] Feature flag hoặc routing có audit log.
- [ ] Assignment và exposure được ghi nhận riêng.
- [ ] Có kiểm tra SRM và chất lượng instrumentation.
- [ ] Guardrail kỹ thuật và sản phẩm có cảnh báo.
- [ ] Có kill switch và quy trình rollback phù hợp.
- [ ] Không để secret hoặc dữ liệu nhạy cảm lọt vào event thử nghiệm.

Sau thử nghiệm:

- [ ] Đạt cỡ mẫu và thời lượng đã định.
- [ ] Phân tích theo phương pháp đã đăng ký trước.
- [ ] Kiểm tra confidence interval, effect size và guardrail.
- [ ] Điều tra SRM hoặc dữ liệu bất thường trước khi kết luận.
- [ ] Ghi lại quyết định giữ, loại bỏ hoặc tiếp tục thử nghiệm.
- [ ] Nếu rollout rộng, theo dõi sức khỏe và kết quả sau phát hành.
- [ ] Gỡ feature flag thử nghiệm khi không còn cần thiết.

## Kết luận

Thử nghiệm A/B là phương pháp đo tác động của một thay đổi bằng cách so sánh các nhóm được phân ngẫu nhiên; triển khai phiên bản là quy trình đưa artifact và cấu hình vào môi trường đích một cách an toàn. Canary, rolling và blue-green quản lý rủi ro vận hành; feature flag điều khiển hành vi tại runtime; A/B test cung cấp bằng chứng về kết quả sản phẩm. Khi tách mục tiêu, giữ assignment ổn định, ghi exposure chính xác, chọn metric và guardrail trước, rồi phối hợp thử nghiệm với rollout có kiểm soát, nhóm có thể đưa ra quyết định phát hành dựa trên cả độ ổn định kỹ thuật và tác động thực tế đến người dùng.
