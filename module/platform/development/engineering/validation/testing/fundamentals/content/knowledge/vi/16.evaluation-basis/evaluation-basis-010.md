# Bằng chứng đủ cho một kết luận và những điều chưa được quan sát

## 1. Một kết quả Pass nói được đến đâu?

Một tester chạy luồng đặt phòng trên staging: gửi yêu cầu tạo booking, API trả 201, giao diện hiển thị “Đã đặt”. Test được đánh dấu Pass. Sau đó, người dùng báo rằng lịch không xuất hiện trên Calendar Provider. Khi điều tra, nhóm phát hiện API đã ghi booking nội bộ nhưng event đồng bộ bị treo trong queue.

Test ban đầu có thể đã Pass theo expected của test case, nhưng kết luận “toàn bộ quá trình đặt và đồng bộ lịch hoạt động đúng” vượt quá những gì đã quan sát. Tester đã kiểm tra response và UI, chưa kiểm tra trạng thái event ở hệ thống ngoài.

Đây là vấn đề về **độ đủ của bằng chứng (evidence sufficiency)**. Một kết luận có trách nhiệm cần phù hợp với:

- Claim cụ thể đang được đưa ra.
- Phạm vi, điều kiện và phiên bản đã kiểm tra.
- Chất lượng và tính độc lập của bằng chứng.
- Những điểm đã quan sát và những điểm chưa quan sát.
- Rủi ro nếu suy rộng từ kết quả hiện có.

Trong chương **Căn cứ đánh giá** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này giúp bạn đánh giá liệu bằng chứng hiện có đã đủ để hỗ trợ một nhận định hay quyết định hay chưa. Bạn sẽ học cách phân biệt sự kiện, suy luận và giả thuyết; nhận diện khoảng trống quan sát; kết hợp nhiều nguồn evidence; diễn đạt mức chắc chắn; và xác định bước kiểm tra tiếp theo.

Sau bài học, bạn có thể:

1. Viết claim có phạm vi rõ và xác định loại bằng chứng cần có.
2. Phân biệt observation, evidence, inference, hypothesis và conclusion.
3. Đánh giá bằng chứng theo tính liên quan, hợp lệ, tin cậy, đầy đủ, độc lập, mới và có thể truy vết.
4. Nhận diện những điều chưa được quan sát, kể cả khi test đã Pass.
5. Hiểu vì sao “không thấy lỗi” không đồng nghĩa “không có lỗi”.
6. Kết hợp log, metric, trace, dữ liệu, test result và nguồn độc lập để kiểm chứng chéo.
7. Đánh giá tính đại diện của mẫu, môi trường và điều kiện thực thi.
8. Trình bày kết luận đúng mức, nêu giới hạn và đề xuất bằng chứng bổ sung theo rủi ro.

**Tình huống xuyên suốt (giả định học tập):** hệ thống đặt phòng họp gồm web UI, Booking API, database, message broker, Calendar Provider và Notification Worker. Tất cả ID, kết quả và số liệu trong bài là ví dụ minh họa, không phải kết quả của một hệ thống thực tế.

## 2. Claim, observation, evidence và conclusion

### 2.1. Claim là nhận định cần được hỗ trợ

Một **claim** là điều bạn muốn khẳng định. Ví dụ:

- API tạo booking trả đúng contract.
- Booking đã xác nhận được lưu bền vững.
- Không có hai booking Confirmed chồng lấn cho cùng phòng.
- Calendar Provider nhận đúng event.
- Hệ thống đáp ứng mục tiêu p95 trong workload tham chiếu.
- Người dùng Viewer không thể hủy booking của người khác.

Claim càng rộng thì càng cần bằng chứng rộng và đa dạng. “API trả 201 cho request hợp lệ” là claim hẹp. “Quy trình đặt phòng luôn hoạt động đúng” là claim rất rộng, bao gồm nhiều vai trò, trạng thái, tích hợp và điều kiện lỗi.

### 2.2. Observation là điều trực tiếp quan sát được

**Observation (quan sát)** là điều được ghi nhận tại một điểm và thời điểm cụ thể:

- HTTP response có status 201.
- UI hiển thị thông báo “Đã đặt”.
- Database query trả về một booking ID.
- Queue có một event với ID xác định.
- Metric p95 trong cửa sổ đo là 1,8 giây.
- Log ghi nhận một lần timeout.

Observation cần đi kèm ngữ cảnh: build, environment, timestamp, test data, account/role và cách thu thập. Nếu thiếu ngữ cảnh, cùng một giá trị có thể bị diễn giải sai.

### 2.3. Evidence là thông tin dùng để hỗ trợ hoặc bác bỏ claim

**Evidence (bằng chứng)** là dữ liệu, kết quả hoặc hồ sơ được dùng để đánh giá một claim. Evidence có thể là:

- Test result và assertion.
- Request/response đã làm sạch dữ liệu nhạy cảm.
- Log, trace và metric.
- Trạng thái dữ liệu trước/sau.
- Báo cáo review hoặc static analysis.
- Bản ghi audit.
- Kết quả khảo sát hoặc quan sát người dùng theo phương pháp đã định.
- Hồ sơ môi trường, build và cấu hình.

Một observation chỉ trở thành bằng chứng hữu ích khi có liên hệ rõ với claim, nguồn, thời điểm và phương pháp thu thập.

### 2.4. Inference và hypothesis

- **Inference (suy luận):** kết luận trung gian rút ra từ một hoặc nhiều quan sát theo logic hoặc mô hình.
- **Hypothesis (giả thuyết):** lời giải thích có thể đúng nhưng cần kiểm tra thêm.
- **Conclusion (kết luận):** nhận định cuối cùng trong phạm vi bằng chứng và tiêu chí đã xác định.

Ví dụ:

| Loại | Nội dung |
| --- | --- |
| Observation | API trả 201 và bookingId BK-1001 |
| Observation | Query trên DB đọc được BK-1001 ở trạng thái Confirmed |
| Observation | Calendar Provider chưa có event tương ứng tại thời điểm T |
| Inference | Luồng ghi booking nội bộ đã hoàn tất, đồng bộ ngoài chưa hoàn tất tại T |
| Hypothesis | Worker có thể chưa nhận event hoặc provider call bị timeout |
| Conclusion có giới hạn | Booking nội bộ đã được xác nhận; chưa có bằng chứng Calendar đã đồng bộ tại thời điểm kiểm tra |

Không nên nâng hypothesis thành root cause nếu chưa có bằng chứng xác minh.

### 2.5. Chuỗi lập luận

~~~mermaid
flowchart TD
    A["Claim cần đánh giá"] --> B["Xác định phạm vi và tiêu chí"]
    B --> C["Thu thập observation"]
    C --> D["Kiểm tra nguồn và chất lượng evidence"]
    D --> E["Đối chiếu với expected / oracle"]
    E --> F["Phân tích inference và khoảng trống"]
    F --> G{"Bằng chứng đủ cho claim trong phạm vi?"}
    G -- "Có" --> H["Kết luận có giới hạn"]
    G -- "Chưa" --> I["Nêu unknowns và thu thập thêm evidence"]
    I --> C
~~~

Một kết luận tốt phải cho người đọc biết claim nào được đánh giá và bằng chứng nào hỗ trợ nó.

## 3. Xác định claim trước khi thu thập bằng chứng

### 3.1. Tách claim rộng thành claim có thể kiểm tra

Claim rộng: “Tính năng đặt phòng hoạt động tốt.”

Có thể tách thành:

1. Người dùng Employee có quyền tạo booking hợp lệ.
2. API trả response đúng contract.
3. Booking được lưu với trạng thái đúng.
4. Không tạo hai booking Confirmed chồng lấn cho cùng phòng.
5. Event Calendar được tạo theo contract.
6. Notification được gửi hoặc giữ trạng thái Pending đúng quy tắc.
7. Người dùng không có quyền không thể đọc/hủy booking ngoài phạm vi.
8. Luồng đặt phòng đáp ứng mục tiêu hiệu năng trong workload đã xác định.

Mỗi claim có oracle, điểm quan sát và giới hạn khác nhau. Tách claim giúp tránh dùng một screenshot để hỗ trợ nhiều nhận định không liên quan.

### 3.2. Viết claim có điều kiện

Một claim kiểm thử nên chỉ rõ:

- **Đối tượng:** chức năng, service, dữ liệu hoặc nhóm người dùng.
- **Hành vi/thuộc tính:** điều cần xác minh.
- **Điều kiện:** build, môi trường, vai trò, dữ liệu, tải.
- **Phạm vi thời gian:** một lần chạy, một cửa sổ đo hay một giai đoạn.
- **Tiêu chí:** nguồn nào định nghĩa Pass/Fail.
- **Giới hạn:** các điều kiện không được bao gồm.

Ví dụ:

> Trên build RC-8 tại staging, với tài khoản Employee và phòng ROOM-A còn trống, API tạo booking hợp lệ trả response theo API-BOOK-v2 và ghi một booking Confirmed có booking ID duy nhất.

Đây là claim có thể được hỗ trợ bằng request/response và truy vấn dữ liệu cuối. Nó không nói gì về Calendar Provider, concurrency hay tải cao.

### 3.3. Dùng claim-evidence matrix

| Claim ID | Claim | Evidence cần có | Điểm chưa được bao gồm |
| --- | --- | --- | --- |
| CL-01 | API trả response đúng contract | Request/response, API version, schema validation | Persistence và side effect |
| CL-02 | Booking được lưu đúng | DB state, booking ID, status, audit | Calendar sync |
| CL-03 | Không tạo booking trùng | Concurrent run, dữ liệu cuối, invariant | Mọi cấu hình/tải production |
| CL-04 | Calendar event được tạo đúng | Provider record, externalReference, trace | Hành vi provider ngoài sandbox |
| CL-05 | p95 đạt mục tiêu | Load report, workload, window, percentile | Tải ngoài profile đã thử |

Claim-evidence matrix giúp nhóm nhận ra claim nào đang có bằng chứng và claim nào mới chỉ là kỳ vọng.

## 4. Các thuộc tính của bằng chứng tốt

### 4.1. Relevance — Tính liên quan

Evidence phải hỗ trợ trực tiếp claim.

Ví dụ, screenshot UI có thể hỗ trợ claim “UI hiển thị thông báo”, nhưng không đủ để chứng minh dữ liệu đã commit trong database. Log của một worker khác cũng không hỗ trợ claim về request đang điều tra nếu không có correlation ID.

### 4.2. Validity — Tính hợp lệ

Phương pháp thu thập phải đo đúng điều cần đánh giá:

- Metric được định nghĩa đúng.
- Oracle dựa trên nguồn có thẩm quyền.
- Test data đáp ứng precondition.
- Điểm đo đúng mốc bắt đầu/kết thúc.
- Công cụ và cấu hình phù hợp.

Ví dụ, đo thời gian health endpoint không hợp lệ nếu claim là người dùng hoàn thành giao dịch đặt phòng trong bao lâu.

### 4.3. Reliability — Tính tin cậy/lặp lại

Evidence cần có phương pháp đủ ổn định để người khác có thể kiểm tra hoặc tái tạo:

- Cùng build và điều kiện cho kết quả có thể giải thích.
- Timestamp và ID đầy đủ.
- Log không bị cắt hoặc sửa sai ý nghĩa.
- Test procedure được ghi.
- Công cụ đo có độ phân giải phù hợp.

Một kết quả duy nhất từ môi trường chập chờn cần được diễn giải thận trọng.

### 4.4. Completeness — Tính đầy đủ

Evidence phải bao phủ các phần cần thiết của claim. Ví dụ claim “booking đã đồng bộ” có thể cần:

- Booking ID nội bộ.
- External reference.
- Provider event ID.
- Trạng thái đồng bộ.
- Thời điểm và phiên bản contract.

Nếu thiếu provider-side evidence, kết luận chỉ có thể nói request đã được gửi hoặc được chấp nhận theo response, tùy contract.

### 4.5. Independence — Tính độc lập

Nhiều nguồn chỉ tăng độ tin cậy khi chúng không đơn thuần lặp lại cùng một dữ liệu hoặc cùng một giả định sai.

Ví dụ:

- UI đọc trạng thái từ API.
- Screenshot UI và response API có thể là hai biểu hiện của cùng một nguồn dữ liệu.
- Truy vấn database độc lập và record từ Calendar Provider có thể bổ sung góc nhìn khác.

Không đếm số ảnh chụp hoặc số log như số bằng chứng độc lập nếu chúng cùng bắt nguồn từ một event.

### 4.6. Freshness — Tính cập nhật

Evidence cần thuộc đúng build, version, môi trường và thời điểm liên quan. Báo cáo load test của build cũ không tự hỗ trợ claim về build mới sau thay đổi connection pool.

### 4.7. Traceability — Khả năng truy vết

Có thể nối evidence tới:

- Test ID/run ID.
- Requirement/risk/claim ID.
- Build/commit.
- Environment/configuration.
- Test data và account.
- Timestamp và correlation ID.
- Defect hoặc quyết định liên quan.

### 4.8. Integrity and provenance — Tính toàn vẹn và nguồn gốc

Cần biết evidence được tạo từ đâu, ai thu thập, có bị chỉnh sửa không và có còn nguyên vẹn không. Khi ẩn thông tin nhạy cảm, ghi rõ cách xử lý. Không đưa token, mật khẩu hoặc dữ liệu cá nhân không cần thiết vào ticket.

### 4.9. Bảng kiểm chất lượng evidence

| Thuộc tính | Câu hỏi kiểm tra |
| --- | --- |
| Liên quan | Evidence có trực tiếp hỗ trợ claim không? |
| Hợp lệ | Phương pháp có đo đúng thuộc tính cần đánh giá không? |
| Tin cậy | Có thể tái kiểm tra hoặc giải thích kết quả không? |
| Đầy đủ | Có thiếu bước, lớp, dữ liệu hoặc trạng thái quan trọng không? |
| Độc lập | Nguồn có thực sự bổ sung thông tin mới không? |
| Cập nhật | Đúng build, version và thời điểm không? |
| Truy vết | Có ID và liên kết tới test/run/requirement không? |
| Toàn vẹn | Nguồn gốc và mọi biến đổi có được ghi nhận không? |

## 5. Độ đủ không đồng nghĩa với số lượng

### 5.1. Nhiều evidence yếu vẫn có thể không đủ

Giả sử có:

- 12 screenshot cùng cho thấy UI hiển thị “Đã đặt”.
- 4 log ở frontend đều ghi “booking success”.
- 3 test chạy cùng một request trên cùng build.

Nếu tất cả đều dựa trên response 201 và không kiểm tra persistence, chúng không chứng minh booking đã được lưu bền vững hoặc đồng bộ ra ngoài.

Ngược lại, một bằng chứng có nguồn gốc rõ, đúng điểm đo và trực tiếp có thể hỗ trợ một claim hẹp rất tốt. Ví dụ truy vấn dữ liệu sau transaction commit có thể chứng minh một booking cụ thể tồn tại ở trạng thái Confirmed tại thời điểm kiểm tra.

### 5.2. Evidence sufficiency phụ thuộc claim

| Claim | Evidence có thể đủ trong phạm vi hẹp | Evidence còn thiếu nếu claim rộng hơn |
| --- | --- | --- |
| UI hiển thị thông báo | Screenshot/video và build | Persistence, side effect |
| API tuân thủ schema | Response đã validate với schema/version | Logic nghiệp vụ và dữ liệu cuối |
| Booking đã commit | Transaction result hoặc dữ liệu đọc lại có thẩm quyền | Durability qua restart/restore |
| Không tạo duplicate trong run | Dữ liệu cuối của run có ID và điều kiện concurrency | Mọi tải, mọi race condition |
| p95 đạt mục tiêu trong workload | Load report với profile/window/metric đúng | Workload khác hoặc production dài hạn |
| Calendar đã đồng bộ | Provider-side event và mapping được xác minh | Các tình huống provider outage và retry |

### 5.3. Phân biệt evidence cho một trường hợp và bằng chứng cho quy luật chung

Một lần chạy Pass có thể hỗ trợ claim “test case này Pass trên build X trong điều kiện Y”. Nó không tự hỗ trợ claim “chức năng luôn đúng”.

Để mở rộng claim, cần bằng chứng về:

- Nhiều điều kiện dữ liệu và trạng thái.
- Các vai trò và đường đi quan trọng.
- Môi trường đại diện.
- Lặp lại hoặc lấy mẫu đủ phù hợp.
- Các failure mode có tác động lớn.
- Rủi ro chưa quan sát được.

## 6. Những điều chưa được quan sát

### 6.1. Unobserved không có nghĩa là không tồn tại

Test có thể không quan sát được:

- Một nhánh code chưa được kích hoạt.
- Một event bị queue giữ lại sau khi API trả response.
- Một lỗi hiếm chỉ xuất hiện khi hai request đồng thời.
- Một dữ liệu cũ chỉ xuất hiện sau migration.
- Một quyền chỉ áp dụng cho role hoặc tenant khác.
- Một sự cố phụ thuộc xuất hiện ngoài thời gian test.
- Một lỗi chỉ xảy ra ở browser/device không thuộc môi trường.

Không có observation về một failure không chứng minh failure không thể xảy ra.

### 6.2. Các loại khoảng trống quan sát

| Khoảng trống | Ví dụ | Cách bổ sung |
| --- | --- | --- |
| Functional path | Chưa thử hủy chuỗi định kỳ | Bổ sung test condition và oracle |
| Data state | Chưa kiểm tra record cuối | Query/đối soát dữ liệu được phép |
| Integration | Chưa xác nhận provider nhận event | Provider-side evidence hoặc trace |
| Timing | Chưa thử timeout/retry | Fault simulation có kiểm soát |
| Concurrency | Chỉ thử request tuần tự | Concurrent test |
| Environment | Chỉ thử Chrome | Mở rộng browser/device theo scope |
| Role/tenant | Chỉ thử Employee tenant A | Thử role và tenant liên quan |
| Duration | Chạy test 2 phút | Soak/endurance theo rủi ro |
| Recovery | Chưa restore backup | Restore drill |
| Observability | Không có correlation ID | Bổ sung tracing hoặc bằng chứng thay thế |

### 6.3. Lập danh sách unknowns

Một unknown nên có:

- Nội dung chưa biết.
- Claim/risk bị ảnh hưởng.
- Lý do chưa quan sát.
- Mức ảnh hưởng nếu giả định sai.
- Cách thu thập bằng chứng.
- Owner và thời điểm xem xét.
- Trạng thái: Open, Investigating, Accepted hoặc Resolved theo quy trình.

Ví dụ:

| Unknown ID | Điều chưa quan sát | Claim bị ảnh hưởng | Hành động |
| --- | --- | --- | --- |
| U-01 | Event có được Calendar Provider lưu sau timeout không? | CL-04 | Kiểm tra provider record và retry |
| U-02 | Booking có tồn tại sau database failover không? | CL-02 | Failover test và data reconciliation |
| U-03 | Viewer ở tenant khác có đọc được booking không? | CL-06 | Authorization/tenant isolation test |
| U-04 | Queue xử lý hết backlog trong thời gian nào? | CL-07 | Đo drain rate và oldest message age |

## 7. “Không thấy lỗi” không phải “không có lỗi”

### 7.1. Negative evidence cần được diễn giải cẩn thận

Giả sử tester chạy 20 lần và không thấy lỗi duplicate. Có thể nói:

> Trong 20 lần chạy theo cấu hình và dữ liệu đã ghi, không quan sát thấy booking duplicate.

Không nên nói:

> Hệ thống không thể tạo booking duplicate.

Câu thứ hai là claim tuyệt đối, vượt quá bằng chứng của 20 lần chạy.

### 7.2. Khả năng phát hiện phụ thuộc cách quan sát

Một test có thể bỏ sót failure nếu:

- Assertion chỉ kiểm tra response, không kiểm tra dữ liệu.
- Log bị thiếu hoặc không có correlation ID.
- Test kết thúc trước khi async processing hoàn tất.
- Query chỉ đọc một tenant hoặc một partition.
- Metric dùng trung bình, che khuất p95/p99.
- Test không kích hoạt race condition.
- Cleanup xóa mất bằng chứng.

Vì vậy, cần kiểm tra **khả năng quan sát (observability)** của chính hoạt động kiểm thử.

### 7.3. Phân biệt absence of evidence và evidence of absence

- **Absence of evidence:** chưa có bằng chứng cho thấy hiện tượng xảy ra.
- **Evidence of absence:** có bằng chứng đủ mạnh trong phạm vi xác định rằng hiện tượng không xảy ra hoặc không tồn tại ở nơi đã kiểm tra.

Ví dụ query xác nhận không có booking Confirmed chồng lấn trong một tập dữ liệu được xác định là bằng chứng cho invariant tại thời điểm query. Nó vẫn không chứng minh không có race condition trong mọi request tương lai.

### 7.4. Negative test cũng cần oracle

Một test “gửi request sai và không thấy lỗi” chưa đủ. Expected có thể là:

- Request bị từ chối với mã lỗi theo contract.
- Không có booking mới.
- Không phát event.
- Không thay đổi trạng thái cũ.
- Audit/security event được ghi theo policy.

Phải kiểm tra cả phản hồi và side effect để xác định hệ thống thực sự từ chối đúng.

## 8. Tính đại diện của mẫu và điều kiện kiểm thử

### 8.1. Test data có đại diện không?

Dữ liệu kiểm thử nên phản ánh các nhóm và điều kiện quan trọng:

- Giá trị bình thường và giá trị biên.
- Dữ liệu cũ và mới.
- Role/tenant khác nhau.
- Múi giờ và locale.
- Dữ liệu lớn hoặc nhiều quan hệ.
- Trạng thái hiếm nhưng có tác động cao.
- Dữ liệu bất thường hoặc không hợp lệ.

Một bộ dữ liệu chỉ chứa booking đơn giản trong một ngày không đại diện cho lịch định kỳ qua tháng/năm hoặc timezone khác.

### 8.2. Environment có đại diện không?

Cần so sánh:

- Phiên bản runtime và service.
- Cấu hình database/queue.
- Network latency và topology.
- Feature flag.
- Credential/scope.
- Dataset và volume.
- Provider sandbox so với provider production.
- Resource limits và scaling policy.

Nếu staging dùng mock provider, test có thể xác minh cách SUT xử lý response mô phỏng nhưng chưa chứng minh tích hợp thật.

### 8.3. Sampling và số lần chạy

Số lần chạy cần phù hợp với claim và mức rủi ro. Không có một con số chung cho mọi test:

- Logic deterministic đơn giản có thể cần tập giá trị biên và phân vùng.
- Race condition cần nhiều lần chạy có điều phối, cùng bằng chứng trạng thái cuối.
- Reliability/soak cần thời lượng đủ để quan sát hiện tượng theo thời gian.
- Usability cần mẫu người dùng và nhiệm vụ phù hợp.
- Performance cần workload, warm-up, thời gian đo và phân bố request được xác định.

Đừng chọn số lần chạy chỉ để đạt một tỷ lệ đẹp.

### 8.4. Mẫu không đại diện có thể tạo kết luận sai

Ví dụ, 100 request từ một tài khoản Employee cùng tenant không hỗ trợ claim rằng phân quyền đúng cho Admin, Viewer và tenant khác. Mẫu lớn nhưng thiếu đa dạng vẫn có thể không đại diện.

## 9. Lặp lại, tái hiện và độ ổn định của bằng chứng

### 9.1. Reproducibility

Một kết quả có thể tái hiện khi người khác có thể lặp lại phương pháp với cùng điều kiện và hiểu vì sao kết quả xuất hiện.

Cần ghi:

- Build/commit và cấu hình.
- Test case/version và test basis.
- Precondition, dữ liệu và account/role.
- Environment và dependency version.
- Steps, workload và timing.
- Random seed hoặc dữ liệu sinh ngẫu nhiên nếu có.
- Expected, actual và evidence.
- Công cụ và phiên bản khi ảnh hưởng kết quả.

### 9.2. Repeatability và reproducibility

Cách dùng thuật ngữ có thể khác nhau giữa tổ chức, nhưng thường phân biệt:

- **Repeatability:** cùng người, cùng thiết bị/cấu hình và phương pháp, chạy lại có kết quả nhất quán.
- **Reproducibility:** người khác hoặc môi trường khác có thể tái thực hiện theo hồ sơ đủ rõ và đánh giá kết quả tương đương trong phạm vi được định nghĩa.

Một test chỉ chạy được trên laptop của tác giả mà không có hướng dẫn hoặc môi trường có thể tái tạo thì evidence khó kiểm chứng độc lập.

### 9.3. Flaky test làm suy yếu kết luận

Nếu cùng điều kiện nhưng kết quả thay đổi, cần tìm nguyên nhân:

- Race condition của sản phẩm.
- Timing assumption trong test.
- Dữ liệu dùng chung.
- Cleanup không đầy đủ.
- External dependency không ổn định.
- Môi trường quá tải hoặc thiếu tài nguyên.
- Assertion dựa trên thứ tự không được bảo đảm.

Không nên tự động retry đến khi Pass rồi bỏ qua các lần Fail. Cần lưu toàn bộ lịch sử và đánh giá liệu flaky behavior có phải chính là failure cần kiểm tra.

## 10. Kết hợp nhiều nguồn để kiểm chứng chéo

### 10.1. Triangulation — đối chiếu nhiều góc nhìn

**Triangulation** là cách kết hợp nhiều nguồn hoặc phương pháp để đánh giá cùng một claim. Ví dụ với claim “booking đã được đồng bộ”:

1. Booking API ghi booking ID.
2. Database có record Confirmed.
3. Message Broker ghi nhận event được publish.
4. Notification/Calendar Worker có trace xử lý.
5. Calendar Provider có event với externalReference tương ứng.

Nếu các nguồn khớp nhau về ID, timestamp và trạng thái, bằng chứng mạnh hơn so với chỉ xem response API.

### 10.2. Nhiều nguồn không tự động có nghĩa độc lập

Ví dụ:

- UI đọc cùng API response.
- Frontend log ghi lại đúng response đó.
- Screenshot chụp UI sau khi response tới.

Ba artifact này có thể cùng dựa trên một nguồn dữ liệu. Chúng hữu ích để chứng minh UI hiển thị, nhưng không phải ba xác minh độc lập về persistence.

### 10.3. Ví dụ evidence chain

| Bước | Nguồn | Điều hỗ trợ | Điều chưa chứng minh |
| --- | --- | --- | --- |
| Request | Client/network trace | Request đã được gửi đúng | Server đã commit |
| Response | API response | API trả kết quả theo contract | Dữ liệu bền vững |
| Persistence | DB record | Record tồn tại tại thời điểm query | Provider đã nhận event |
| Messaging | Broker/message log | Event được publish/ack theo contract | Consumer đã xử lý |
| Consumer | Worker trace | Worker đã xử lý event | Provider lưu đúng |
| External state | Provider record | Event tồn tại với mapping đúng | Mọi người dùng đã thấy event |

Một evidence chain giúp tìm điểm dừng của bằng chứng. Nếu thiếu một mắt xích, hãy thu hẹp claim cho phù hợp.

### 10.4. Đối chiếu dữ liệu cần có khóa chung

Khi so sánh nhiều nguồn, dùng ID có ý nghĩa:

- Request ID/correlation ID.
- Booking ID.
- Event ID/message ID.
- External reference.
- Tenant ID đã được làm sạch hoặc mã hóa phù hợp.
- Timestamp và version.

Nếu chỉ ghép log theo thời gian gần nhau, có thể nhầm hai giao dịch khác nhau.

## 11. Đánh giá tính chắc chắn và mức độ suy luận

### 11.1. Dùng ngôn ngữ phản ánh mức bằng chứng

| Mức diễn đạt | Khi nào phù hợp | Ví dụ |
| --- | --- | --- |
| Đã quan sát trực tiếp | Có artifact rõ và đúng nguồn | “Response của request R-14 là 201.” |
| Được hỗ trợ trong phạm vi | Nhiều bằng chứng phù hợp, phạm vi rõ | “Trong run R-14, booking được lưu và đọc lại thành công.” |
| Có dấu hiệu/khả năng | Bằng chứng gợi ý nhưng chưa xác nhận | “Log cho thấy worker có thể đã timeout.” |
| Chưa đủ bằng chứng | Thiếu nguồn hoặc điều kiện | “Chưa thể xác nhận Calendar Provider đã lưu event.” |
| Bị bác bỏ trong điều kiện thử | Test tạo phản ví dụ với oracle rõ | “Hai request đồng thời tạo hai booking Confirmed trong run này.” |

Tránh dùng từ “chắc chắn”, “luôn luôn”, “không bao giờ” nếu phương pháp không thể hỗ trợ claim tuyệt đối.

### 11.2. Không gán phần trăm confidence tùy ý

Một nhãn High/Medium/Low có thể hữu ích nếu nhóm định nghĩa tiêu chí. Nhưng ghi “95% tin cậy” mà không có mô hình thống kê, sampling method và giả định phù hợp tạo ra độ chính xác giả.

Nếu dùng confidence label, nên giải thích:

- Chất lượng oracle.
- Mức bao phủ điều kiện quan trọng.
- Tính đại diện của môi trường/dữ liệu.
- Tính độc lập của nguồn.
- Tính lặp lại.
- Khoảng trống và rủi ro còn lại.

### 11.3. Bằng chứng hỗ trợ claim, không chứng minh mọi điều xung quanh

Một test Pass cho API response không chứng minh:

- Database bền vững qua failover.
- External provider đã đồng bộ.
- Tất cả role đều được phân quyền đúng.
- Hiệu năng đạt ở mọi tải.
- Không có lỗi trong các nhánh chưa chạy.

Giữ từng kết luận gắn với đúng claim và phạm vi.

## 12. Phân biệt tương quan, nguyên nhân và tác động

### 12.1. Hai sự kiện cùng xảy ra chưa chứng minh quan hệ nhân quả

Ví dụ, sau khi triển khai build RC-8, error rate tăng và queue lag cũng tăng. Có thể queue lag góp phần làm request thất bại, nhưng cũng có thể cả hai cùng do một dependency ngoài hoặc tải tăng.

Để xác định nguyên nhân, cần:

- Timeline chính xác.
- Change/deployment record.
- Correlation ID và trace.
- Đối chứng trước/sau nếu phù hợp.
- Kiểm tra từng dependency.
- Controlled reproduction hoặc fault injection được phê duyệt.
- Xác minh giả thuyết bằng dữ liệu.

### 12.2. Không kết luận root cause từ một symptom

| Observation | Giả thuyết có thể | Bằng chứng cần thêm |
| --- | --- | --- |
| API timeout | DB chậm, network, connection pool hoặc provider chậm | Trace span, DB metrics, network logs |
| Booking thiếu sau failover | Replication lag hoặc transaction chưa commit | Commit marker, replication log, recovery point |
| Notification gửi hai lần | Duplicate event hoặc consumer không idempotent | Message ID, delivery count, notification records |
| UI hiển thị dữ liệu cũ | Cache stale hoặc query không cập nhật | Cache key/TTL, API response, DB state |

Một báo cáo nên tách **symptom đã quan sát**, **nguyên nhân nghi ngờ** và **nguyên nhân đã xác nhận**.

### 12.3. So sánh trước/sau cần kiểm soát biến

Nếu build, dữ liệu, môi trường, tải và cấu hình đều thay đổi cùng lúc, khó quy kết thay đổi nào tạo kết quả. Khi có thể, thay đổi một yếu tố mỗi lần hoặc ghi rõ các biến không thể giữ cố định.

## 13. Bằng chứng cho các loại claim phổ biến

### 13.1. Claim chức năng

Ví dụ: “Owner có thể hủy booking hợp lệ.”

Evidence nên gồm:

- Requirement/acceptance criteria.
- Account/role và booking state.
- Request hoặc thao tác UI.
- Response.
- Trạng thái cuối.
- Side effect liên quan như audit/calendar nếu thuộc phạm vi.

### 13.2. Claim dữ liệu và tính toàn vẹn

Ví dụ: “Booking đã Confirmed không bị mất sau restart.”

Evidence nên gồm:

- Record ID và trạng thái trước restart.
- Timestamp commit hoặc transaction acknowledgment.
- Restart event và build/config.
- Query sau restart.
- Đối chiếu số lượng, khóa và invariant.
- Giới hạn về replica/backup nếu chưa kiểm tra.

### 13.3. Claim hiệu năng

Ví dụ: “p95 API tìm phòng dưới 2 giây ở 50 VU.”

Evidence nên ghi:

- Workload profile và concurrency.
- Warm-up và duration.
- Request mix và dữ liệu.
- Môi trường/hardware.
- Percentile calculation và số mẫu.
- Error rate, throughput và resource metrics.
- Outlier, retry và failed request handling.

Chỉ ghi trung bình latency là không đủ nếu claim dùng p95.

### 13.4. Claim bảo mật

Ví dụ: “Viewer không thể đọc booking riêng tư.”

Evidence nên gồm:

- Threat/requirement hoặc policy.
- Tài khoản Viewer và tenant.
- Endpoint/resource thử.
- Response và side effect.
- Kiểm tra truy cập bằng role/tenant khác.
- Audit/security log phù hợp.

Một test 403 cho một endpoint không chứng minh mọi endpoint đều được bảo vệ.

### 13.5. Claim usability/accessibility

Evidence có thể cần:

- Kịch bản và nhóm người dùng đại diện.
- Thiết bị/browser và công nghệ hỗ trợ.
- Rubric hoặc tiêu chí đánh giá.
- Quan sát task completion, lỗi và phản hồi.
- Số người tham gia và giới hạn mẫu.
- Kết quả định tính và định lượng phù hợp.

Một reviewer nội bộ nói “dễ dùng” không đủ để khẳng định toàn bộ người dùng đều hoàn thành tác vụ.

## 14. Khi nào cần thu thập thêm bằng chứng?

### 14.1. Dấu hiệu evidence chưa đủ

- Claim rộng hơn test đã chạy.
- Oracle chưa được phê duyệt.
- Chỉ quan sát một lớp trong luồng nhiều hệ thống.
- Dữ liệu hoặc môi trường không đại diện.
- Kết quả không tái hiện được.
- Nguồn evidence phụ thuộc lẫn nhau.
- Metric không đúng định nghĩa claim.
- Test quan trọng đang Blocked/Not Run.
- Có finding hoặc failure chưa được giải thích.
- Một rủi ro có tác động cao chưa có phép kiểm tra.

### 14.2. Chọn evidence tiếp theo theo giá trị thông tin

Không phải cứ thu thập thêm dữ liệu là tốt. Chọn phép kiểm tra có khả năng giảm bất định lớn nhất:

1. Claim nào đang ảnh hưởng quyết định?
2. Khoảng trống nào làm claim chưa được hỗ trợ?
3. Phép kiểm tra nào phân biệt được các giả thuyết?
4. Nguồn nào độc lập và đáng tin?
5. Có thể chạy trong môi trường an toàn không?
6. Kết quả sẽ làm thay đổi quyết định như thế nào?

Ví dụ, nếu chưa biết Calendar Provider có lưu event sau timeout, chụp thêm screenshot UI không giúp nhiều. Query provider theo externalReference hoặc trace provider-side có giá trị thông tin cao hơn.

### 14.3. Dừng khi đủ cho quyết định trong phạm vi

“Đủ bằng chứng” không có nghĩa thu thập mọi dữ liệu có thể. Dừng khi:

- Claim đã được giới hạn rõ.
- Bằng chứng có chất lượng phù hợp.
- Rủi ro trọng yếu đã được đánh giá.
- Khoảng trống còn lại được công khai.
- Người có thẩm quyền có đủ thông tin để chọn hành động.
- Bằng chứng bổ sung dự kiến không thay đổi đáng kể quyết định hoặc đã được cân nhắc theo chi phí/rủi ro.

Điều kiện dừng cần phù hợp với mức độ nghiêm trọng. Rủi ro bảo mật hoặc mất dữ liệu lớn đòi hỏi bằng chứng mạnh hơn một lỗi thẩm mỹ nhỏ.

## 15. Báo cáo kết luận và giới hạn bằng chứng

### 15.1. Cấu trúc báo cáo claim-evidence

Một báo cáo nên trả lời:

1. **Claim:** điều gì đang được đánh giá?
2. **Scope:** build, môi trường, role, dữ liệu và thời gian nào?
3. **Test basis/oracle:** expected lấy từ đâu?
4. **Evidence:** artifact và kết quả nào hỗ trợ?
5. **Quality:** bằng chứng có liên quan, hợp lệ, độc lập và cập nhật không?
6. **Unknowns:** điều gì chưa quan sát hoặc chưa được xác minh?
7. **Conclusion:** claim được hỗ trợ ở mức nào?
8. **Risk/next action:** rủi ro còn lại, phép kiểm tra tiếp và owner?

### 15.2. Ví dụ kết luận có giới hạn

**Claim:** booking được lưu khi API tạo trả thành công.

> Trên build RC-8 tại staging, với tài khoản Employee và request R-14, API trả 201 theo contract API-BOOK-v2. Truy vấn dữ liệu sau response xác nhận booking BK-1001 tồn tại ở trạng thái Confirmed. Evidence hỗ trợ claim rằng booking này được lưu trong database tại thời điểm kiểm tra. Chưa kiểm tra durability qua database failover hoặc restore; cũng chưa xác nhận Calendar Provider đã nhận event. Vì vậy kết luận không mở rộng sang khả năng phục hồi hoặc đồng bộ ngoài.

### 15.3. Ví dụ báo cáo chưa đủ bằng chứng

**Claim:** mọi booking được xác nhận đều đồng bộ lên Calendar Provider.

> Trong run R-22, 18/18 request tạo booking nhận response 201 và UI hiển thị “Đã đặt”. Nhóm chưa thu thập provider-side record hoặc xác minh event consumer đã xử lý. Các quan sát hiện tại chỉ hỗ trợ response và hiển thị ở SUT; chưa đủ bằng chứng để kết luận Calendar Provider đã lưu đủ 18 event. Cần đối chiếu externalReference và provider event ID cho từng booking, đồng thời kiểm tra queue backlog và retry.

### 15.4. Không che giấu giới hạn trong phần ghi chú

Đặt limitation ngay cạnh claim liên quan. Không để một dòng “còn một số giới hạn” ở cuối báo cáo nếu người đọc có thể hiểu phần kết luận phía trên là tuyệt đối.

## 16. Bài thực hành: đánh giá bằng chứng cho một claim

### 16.1. Tình huống

Nhóm kiểm thử một build của Booking System. Kết quả giả định:

- 20 request tạo booking hợp lệ đều trả 201.
- UI hiển thị “Đã đặt” cho cả 20.
- Truy vấn database tìm thấy 20 booking Confirmed.
- Queue log cho thấy 20 event đã được publish.
- Notification Worker xử lý 19 event.
- Calendar Provider sandbox có 18 event.
- Hai event chưa xuất hiện có thể đang chờ retry; chưa có trace đầy đủ để xác định.
- Test chỉ dùng một tài khoản Employee, một tenant và một khung giờ không xung đột.

**Nhiệm vụ:**

1. Viết ít nhất ba claim riêng, không gộp toàn bộ luồng thành một câu.
2. Phân loại các observation và evidence hiện có.
3. Claim nào được hỗ trợ tốt? Claim nào chưa đủ?
4. Chỉ ra hai nguồn evidence có thể không độc lập.
5. Liệt kê những điều chưa được quan sát.
6. Đề xuất ba bước thu thập thêm evidence có giá trị thông tin cao.
7. Viết kết luận có giới hạn cho claim “booking được lưu”.
8. Viết kết luận “chưa đủ bằng chứng” cho claim “mọi event đã đồng bộ”.
9. Nêu các điều kiện cần kiểm tra thêm trước khi mở rộng claim sang mọi role/tenant.

### 16.2. Gợi ý phân tích

| Claim | Evidence | Đánh giá |
| --- | --- | --- |
| API trả response thành công cho 20 request | 20 response 201 | Được hỗ trợ trong run và điều kiện ghi nhận |
| 20 booking được lưu Confirmed | DB có 20 record Confirmed | Được hỗ trợ tại thời điểm query; chưa chứng minh durability |
| 20 event đã publish | Queue log có 20 publish | Được hỗ trợ theo log/broker semantics |
| Notification xử lý đủ 20 | Worker xử lý 19 | Bị bác bỏ bởi dữ liệu hiện có hoặc chưa đạt |
| Calendar có đủ 20 event | Provider có 18 | Chưa đạt; thiếu 2 event |
| Hệ thống hoạt động đúng với mọi role | Chỉ thử Employee | Chưa đủ bằng chứng |

### 16.3. Bằng chứng tiếp theo có ích

- Truy vấn queue/DLQ theo event ID để xác định hai event còn thiếu.
- Lấy worker trace và retry history theo correlation ID.
- Đối chiếu provider records theo externalReference.
- Chạy lại với Viewer/Admin và tenant khác theo scope.
- Kiểm tra dữ liệu cuối và side effect sau khi retry hoàn tất.

### 16.4. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Tách claim theo lớp và hành vi.
- Phân biệt observation với inference.
- Không coi 20 response 201 là bằng chứng cho 20 provider events.
- Nêu rõ hai event chưa xuất hiện và trạng thái chưa biết.
- Chọn bước kiểm tra bổ sung để giải quyết đúng khoảng trống.
- Kết luận có phạm vi, build, điều kiện và limitation.

## 17. Mẫu hồ sơ dùng trong dự án

### 17.1. Claim-evidence record

~~~text
Claim ID:
Claim statement:
Requirement / risk / decision:
Scope (build, environment, role, data, time):
Expected / oracle:
Evidence IDs and sources:
Direct observations:
Inference:
Hypotheses not yet verified:
Evidence quality (relevance, validity, reliability, independence, freshness):
Conclusion within scope:
Unknowns / limitations:
Next evidence / owner:
~~~

### 17.2. Observation log

~~~text
Observation ID:
Timestamp / timezone:
Build / environment:
Test run / test case:
Account / role / tenant:
Input / initial state:
Observed value or event:
Source (API, UI, DB, log, metric, trace):
Correlation / entity ID:
Collection method:
Sanitization / transformation:
Evidence location:
~~~

### 17.3. Unknowns register

~~~text
Unknown ID:
What is not observed or not known:
Affected claim / risk:
Why it matters:
Current assumptions:
Potential impact if assumption is wrong:
Evidence needed:
Owner:
Due date / review trigger:
Status:
~~~

### 17.4. Conclusion summary

~~~text
Claim:
Scope and conditions:
Test basis / oracle:
Evidence supporting:
Evidence contradicting:
Unobserved areas:
Quality and independence of evidence:
Conclusion (supported / partially supported / not supported / inconclusive):
Residual risk:
Next action / owner:
Decision authority:
~~~

## 18. Những sai lầm thường gặp khi đánh giá bằng chứng

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Claim rộng hơn test đã chạy | Kết luận vượt phạm vi | Chia claim và nêu điều kiện |
| Chỉ dựa vào response 200/201 | Bỏ sót persistence và side effect | Kiểm tra trạng thái cuối ở các lớp cần thiết |
| Đếm nhiều log cùng nguồn thành bằng chứng độc lập | Đánh giá quá cao độ chắc chắn | Xác định nguồn gốc và quan hệ phụ thuộc |
| Không ghi build/version | Evidence không áp dụng được cho release hiện tại | Gắn evidence với build và contract version |
| Không nêu điều chưa quan sát | Người đọc tưởng đã bao phủ hết | Duy trì unknowns register và limitation |
| Xem không thấy lỗi là không có lỗi | Bỏ qua điều kiện chưa được kích hoạt | Nêu số lần, điều kiện và miền chưa thử |
| Dùng metric không đúng claim | Đo sai thuộc tính | Định nghĩa SLI, điểm đo và cửa sổ |
| Gán nguyên nhân từ tương quan | Điều tra sai hướng | Tách symptom, hypothesis và root cause |
| Ghi confidence phần trăm tùy ý | Tạo độ chính xác giả | Định nghĩa rubric và cơ sở đánh giá |
| Retry đến khi Pass rồi bỏ lần Fail | Che flaky/failure | Giữ lịch sử mọi lần chạy và điều tra |
| Chỉ ghi kết luận, không ghi oracle | Không thể giải thích Pass/Fail | Liên kết test basis và expected |
| Thu thập evidence nhạy cảm quá mức | Tạo rủi ro bảo mật/quyền riêng tư | Sanitization, least privilege và retention |

## 19. Tổng kết: kết luận chỉ mạnh trong phạm vi bằng chứng

Bằng chứng đủ không được xác định bằng số lượng artifact hoặc tỷ lệ Pass đơn lẻ. Nó phụ thuộc vào **claim đang đánh giá, test basis và oracle, chất lượng nguồn, tính đại diện của điều kiện, khả năng quan sát và những khoảng trống còn lại**.

Hãy giữ sáu nguyên tắc:

1. **Viết claim rõ:** nêu đối tượng, hành vi, build, điều kiện và phạm vi.
2. **Phân biệt sự kiện và suy luận:** ghi observation trước, hypothesis sau.
3. **Đánh giá chất lượng evidence:** liên quan, hợp lệ, tin cậy, đầy đủ, độc lập, mới và truy vết được.
4. **Tìm những điều chưa quan sát:** test Pass không chứng minh các đường đi chưa chạy.
5. **Kiểm chứng chéo khi cần:** kết hợp nguồn độc lập và kiểm tra trạng thái cuối.
6. **Giới hạn kết luận:** nêu rõ điều đã hỗ trợ, điều chưa biết và bước tiếp theo.

Một báo cáo kiểm thử tốt không cố tạo cảm giác chắc chắn tuyệt đối. Nó giúp người đọc biết **điều gì đã được chứng minh trong điều kiện nào, điều gì mới chỉ là suy luận và điều gì vẫn chưa được quan sát**. Đó là cơ sở để đưa ra quyết định chất lượng minh bạch và có trách nhiệm.
