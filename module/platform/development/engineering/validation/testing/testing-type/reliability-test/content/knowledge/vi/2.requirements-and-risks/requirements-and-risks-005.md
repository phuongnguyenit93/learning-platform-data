# Xác định mức suy giảm có thể chấp nhận

Một hệ thống có độ tin cậy tốt không nhất thiết phải giữ nguyên mọi chức năng trong mọi tình huống. Khi một dependency chậm, lưu lượng tăng đột biến hoặc một vùng hạ tầng gặp sự cố, dịch vụ có thể phải giảm một phần chức năng để bảo vệ những hành trình quan trọng. Điều cần xác định trước là **phần nào được phép suy giảm, suy giảm đến mức nào, trong bao lâu, ảnh hưởng đến ai và phải phục hồi ra sao**.

Đó là mức suy giảm có thể chấp nhận (acceptable degradation). Đây là một yêu cầu vận hành và sản phẩm có thể đo được, không phải một nhận xét chung như “hệ thống vẫn chạy được”. Yêu cầu phải gắn với trải nghiệm người dùng, SLI/SLO, giới hạn dữ liệu, phạm vi ảnh hưởng và mục tiêu phục hồi. Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, các yêu cầu này là cơ sở để xây kịch bản kiểm thử lỗi dependency, quá tải, fault injection, failover, chạy dài hạn và khôi phục theo RTO/RPO.

## 1. Mô tả mức suy giảm bằng hành vi người dùng

Hãy bắt đầu từ hành trình người dùng và kết quả nghiệp vụ. Một API trả mã 200 chưa chắc có nghĩa chức năng còn sử dụng được: phản hồi có thể thiếu dữ liệu, quá chậm hoặc chứa trạng thái cũ. Tương tự, một endpoint trả lỗi không đồng nghĩa toàn bộ sản phẩm đã ngừng hoạt động nếu chức năng đó là tùy chọn và có phương án thay thế rõ ràng.

Phân biệt ba trạng thái cơ bản:

- **Hoạt động bình thường:** các chức năng và chất lượng dịch vụ nằm trong mục tiêu đã công bố.
- **Suy giảm có kiểm soát:** một số chức năng không cốt lõi bị tắt, giới hạn hoặc thay bằng phương án dự phòng; các hành trình ưu tiên vẫn đáp ứng ngưỡng chất lượng và các bất biến dữ liệu, bảo mật được giữ nguyên.
- **Mất dịch vụ hoặc suy giảm không chấp nhận được:** hành trình quan trọng không thể hoàn thành, chất lượng vượt ngưỡng cho phép, dữ liệu sai hoặc mất, hay hệ thống không thể phục hồi trong mục tiêu.

Ví dụ, khi dịch vụ gợi ý sản phẩm gặp lỗi, trang bán hàng có thể hiển thị danh sách phổ biến đã được lưu cache trong thời gian giới hạn. Người dùng vẫn tìm kiếm và thanh toán được. Nếu hệ thống thanh toán không xác nhận được kết quả giao dịch, việc tự ý coi giao dịch là thành công để giữ tỷ lệ khả dụng là không chấp nhận được. Mức suy giảm phải phản ánh ý nghĩa của hành trình và rủi ro nghiệp vụ, không chỉ trạng thái kỹ thuật.

## 2. Xác định chức năng ưu tiên và ranh giới không được vi phạm

Không phải mọi chức năng có cùng mức quan trọng. Với từng hành trình, hãy xác định người dùng cần hoàn thành việc gì, hậu quả nếu thất bại, có phương án thay thế không và dữ liệu nào bị tác động.

| Nhóm chức năng | Hành vi khi có sự cố | Ranh giới cần giữ |
|---|---|---|
| Cốt lõi, có tác động tài chính hoặc dữ liệu | Duy trì nếu còn an toàn; nếu không thể xác nhận kết quả thì từ chối có kiểm soát hoặc đưa vào trạng thái chờ xác minh | Không tạo giao dịch trùng, không báo thành công giả, không mất bản ghi đã xác nhận |
| Cốt lõi nhưng có thể trì hoãn | Có thể xếp hàng, xử lý bất đồng bộ hoặc giới hạn tốc độ | Không vượt giới hạn hàng đợi, không đảo thứ tự khi thứ tự có ý nghĩa, có trạng thái để người dùng theo dõi |
| Hỗ trợ, không thiết yếu | Có thể dùng cache, kết quả gần đúng trong giới hạn hoặc tạm tắt | Phải công bố độ mới dữ liệu và thời hạn fallback; không gây nhầm lẫn |
| Phân tích, cá nhân hóa hoặc tác vụ nền | Có thể giảm tần suất, trì hoãn hoặc tạm dừng | Không chiếm tài nguyên khiến chức năng cốt lõi bị ảnh hưởng; dữ liệu được xử lý bù khi phục hồi nếu cần |

Sau khi phân loại, xác định các **invariant** không được vi phạm ở bất kỳ chế độ suy giảm nào. Ví dụ: kiểm tra quyền truy cập vẫn phải thực hiện; không trả dữ liệu của tenant khác; không ghi nhận một khoản thanh toán thành công nếu chưa có xác nhận đáng tin cậy; không làm mất thao tác ghi đã được xác nhận bền vững. Những yêu cầu này là giới hạn cứng, không thể đổi lấy một SLI khả dụng đẹp hơn.

Nên xác định cả nhóm người dùng và phạm vi địa lý hoặc tenant. Một sự cố chỉ ảnh hưởng một tenant có thể chấp nhận được trong khi các tenant khác vẫn hoạt động; ngược lại, nếu mọi tenant cùng bị chậm thì mức độ ảnh hưởng khác hẳn. Hãy mô tả blast radius dự kiến và blast radius tối đa cho phép.

## 3. Chuyển kỳ vọng thành SLI và SLO

SLI (Service Level Indicator) là chỉ số đo chất lượng dịch vụ thực tế. SLO (Service Level Objective) là mục tiêu đặt cho chỉ số đó trong một cửa sổ thời gian. Để xác định mức suy giảm, cần chọn SLI phản ánh đúng hành trình và có thể đo trong cả trạng thái bình thường lẫn khi có lỗi.

| Khía cạnh | Cách đo có thể dùng | Câu hỏi về mức suy giảm |
|---|---|---|
| Khả dụng theo hành trình | Tỷ lệ thao tác hợp lệ hoàn tất thành công | Bao nhiêu request hoặc giao dịch có thể thất bại trong cửa sổ đo? |
| Độ trễ | p50, p95, p99 theo hành trình hoặc endpoint | Độ trễ tối đa nào người dùng còn chấp nhận được? |
| Tính đúng đắn | Tỷ lệ kết quả đúng; kiểm tra invariant; số giao dịch sai | Có loại kết quả sai nào tuyệt đối không được phép xuất hiện? |
| Độ mới dữ liệu | Tuổi dữ liệu, replication lag, thời điểm cập nhật có thể đọc | Có thể dùng dữ liệu cache cũ tối đa bao lâu và cho chức năng nào? |
| Khả năng xử lý | Throughput, độ sâu hàng đợi, thời gian chờ | Có thể trì hoãn bao nhiêu công việc và trong thời gian nào? |
| Phục hồi | Thời gian khôi phục dịch vụ và điểm dữ liệu phục hồi | Dịch vụ phải trở lại khi nào và dữ liệu được phép lùi đến đâu? |

Một SLI phải nêu rõ mẫu số và cách loại trừ. Ví dụ, tỷ lệ thành công nên tính trên các thao tác hợp lệ đã được xác định trước; không nên loại các request lỗi chỉ vì chúng phát sinh trong lúc hệ thống chịu tải. Với latency, cần chọn percentile phù hợp vì trung bình có thể che khuất nhóm người dùng chịu độ trễ rất cao. Với dữ liệu, một phản hồi nhanh nhưng cũ hoặc sai không được tính như kết quả thành công nếu hợp đồng yêu cầu dữ liệu mới và chính xác.

SLO cần có cửa sổ đo, ngưỡng và phạm vi. Nếu chỉ nói “99,9% khả dụng” mà không định nghĩa hành trình, loại request, cửa sổ thời gian và tiêu chí thành công thì không thể dùng nó làm điều kiện pass/fail. Error budget là phần sai lệch SLO còn có thể tiêu thụ trong cửa sổ đo; khi ngân sách gần hết, nhóm có thể giảm thay đổi rủi ro hoặc ưu tiên khắc phục độ tin cậy.

Không có một con số SLO phù hợp cho mọi hệ thống. Ngưỡng phải được thống nhất từ cam kết với người dùng, tác động nghiệp vụ, năng lực kỹ thuật và chi phí duy trì. Các con số trong ví dụ minh họa phải được thay bằng mục tiêu do chủ dịch vụ và bên liên quan phê duyệt.

## 4. Mô tả rõ chế độ suy giảm và cách chuyển đổi

Một chế độ suy giảm tốt phải có hành vi xác định trước. Hệ thống cần biết tín hiệu nào kích hoạt chế độ đó, thành phần nào ra quyết định, chức năng nào bị giới hạn, người dùng nhận được phản hồi gì và điều kiện nào cho phép trở lại bình thường.

Các chiến lược thường gặp gồm:

- **Tắt chức năng tùy chọn:** tạm ngừng gợi ý, báo cáo nâng cao hoặc nội dung cá nhân hóa để giải phóng tài nguyên cho luồng cốt lõi.
- **Dùng cache hoặc dữ liệu dự phòng:** tiếp tục phục vụ dữ liệu đã lưu trong giới hạn tuổi rõ ràng; hiển thị thời điểm cập nhật nếu độ mới có ý nghĩa với người dùng.
- **Chuyển sang xử lý bất đồng bộ:** nhận yêu cầu vào hàng đợi rồi trả mã theo dõi, nhưng chỉ khi nghiệp vụ cho phép trì hoãn và có giới hạn dung lượng, thời gian chờ.
- **Giới hạn tải có chọn lọc:** rate limit, load shedding hoặc ưu tiên request quan trọng để tránh quá tải dây chuyền.
- **Giảm chất lượng có kiểm soát:** giảm độ chi tiết hoặc tần suất cập nhật của một chức năng hỗ trợ, trong khi vẫn giữ tính đúng đắn của kết quả cốt lõi.
- **Chuyển đổi dự phòng:** định tuyến sang vùng hoặc node khác khi có đủ điều kiện an toàn về năng lực, dữ liệu và quyền ghi.

```mermaid
flowchart TD
    A[Theo dõi SLI và tín hiệu sức khỏe] --> B{Có vượt ngưỡng kích hoạt?}
    B -->|Không| A
    B -->|Có| C[Đánh giá phạm vi và dependency]
    C --> D[Chọn chế độ suy giảm đã định nghĩa]
    D --> E[Giữ hành trình ưu tiên và invariant]
    E --> F[Đo SLI, tác động và thời lượng]
    F --> G{Điều kiện phục hồi đã ổn định?}
    G -->|Chưa| D
    G -->|Rồi| H[Khôi phục từng bước và xác minh]
    H --> A
```

Ngưỡng kích hoạt nên có hysteresis hoặc thời gian ổn định để tránh bật/tắt chế độ liên tục khi chỉ số dao động quanh ngưỡng. Khi phục hồi, nên đưa tải trở lại từng bước và theo dõi SLI để tránh tạo thêm một đợt quá tải. Cần ghi lại ai hoặc thành phần nào đã kích hoạt chế độ, thời điểm bắt đầu/kết thúc và lý do chuyển trạng thái.

## 5. Đánh giá các rủi ro khi suy giảm

Mỗi lựa chọn giảm chức năng đều có đánh đổi. Cache giảm tải dependency nhưng có thể trả dữ liệu cũ. Hàng đợi giúp hấp thụ đỉnh tải nhưng có thể tăng độ trễ và làm công việc hết hạn. Retry giúp vượt lỗi thoáng qua nhưng có thể khuếch đại quá tải. Failover giúp tiếp tục phục vụ nhưng có thể tạo split-brain hoặc chuyển tải sang node không đủ capacity.

Hãy đánh giá tối thiểu các nhóm rủi ro sau:

| Nhóm rủi ro | Câu hỏi đánh giá | Bằng chứng cần thu thập |
|---|---|---|
| Dependency và lan truyền lỗi | Dependency hỏng có chiếm hết worker, connection hoặc queue không? | Trace liên dịch vụ, timeout, retry count, queue depth, circuit breaker state |
| Quá tải và cạn tài nguyên | Khi nào hệ thống bắt đầu từ chối hoặc tăng độ trễ? Tài nguyên có hồi phục sau tải đỉnh không? | Throughput, p95/p99, CPU, memory, connection, file descriptor, queue |
| Tính nhất quán và độ bền dữ liệu | Dữ liệu cũ có được phục vụ ở nơi được phép? Ghi đã ACK có tồn tại sau failover không? | Đối soát dữ liệu, replication lag, log giao dịch, idempotency key |
| Phạm vi ảnh hưởng | Sự cố có lan sang tenant, vùng hoặc chức năng khác không? | Tỷ lệ lỗi theo tenant/region/journey, sơ đồ phụ thuộc, traffic distribution |
| Bảo mật và quyền riêng tư | Chế độ fallback có bỏ qua kiểm tra quyền hoặc làm lộ dữ liệu không? | Kiểm thử authorization, audit log, kiểm tra cách ly tenant |
| Khôi phục | Hệ thống có phục hồi đúng trong RTO/RPO và xử lý hết công việc tồn không? | Timeline, điểm phục hồi dữ liệu, queue drain, kiểm tra invariant sau phục hồi |

Không nên đưa các yêu cầu bảo mật, quyền riêng tư, tính toàn vẹn hoặc quy định lưu giữ dữ liệu vào nhóm “có thể giảm”. Chúng phải là điều kiện bắt buộc của mọi chế độ. Nếu không thể đảm bảo điều kiện đó, hệ thống cần từ chối thao tác hoặc chuyển sang quy trình xác minh an toàn.

## 6. Đặt ngưỡng định lượng và giới hạn thời gian

Mỗi yêu cầu suy giảm nên trả lời được sáu câu hỏi:

1. **Điều kiện kích hoạt:** chỉ số hoặc sự kiện nào cho biết cần chuyển chế độ? Ví dụ: p99 vượt ngưỡng liên tục trong một khoảng thời gian, dependency timeout tăng hoặc node mất health check.
2. **Phạm vi:** tenant, vùng, endpoint hay loại request nào bị ảnh hưởng? Phạm vi tối đa cho phép là bao nhiêu?
3. **Mức suy giảm:** chức năng nào bị tắt, dữ liệu được phép cũ đến đâu, throughput tối thiểu còn phải phục vụ là bao nhiêu?
4. **Thời lượng:** chế độ có thể kéo dài bao lâu trước khi cần hành động bổ sung hoặc thông báo người dùng?
5. **Điều kiện dừng và phục hồi:** tín hiệu nào buộc phải ngừng nhận tải, failover hoặc chuyển sang quy trình an toàn? Cần ổn định trong bao lâu trước khi khôi phục?
6. **Bằng chứng:** metric, log, trace, sự kiện và đối soát nào chứng minh yêu cầu đã được đáp ứng?

Ngưỡng cần có đơn vị, cửa sổ đo và cách tổng hợp. “Queue không quá lớn” cần được chuyển thành số lượng hoặc thời gian chờ tối đa. “Cache đủ mới” cần nêu tuổi tối đa và loại thao tác được phép dùng dữ liệu đó. “Phục hồi nhanh” cần gắn với RTO. Với RPO, cần xác định loại ghi nào được coi là đã xác nhận và cách tìm điểm dữ liệu nhất quán sau phục hồi.

Ví dụ minh họa cho một dịch vụ tìm kiếm: khi dependency gợi ý không phản hồi, hệ thống được phép tắt phần gợi ý và tiếp tục tìm kiếm cơ bản; kết quả cache phải không quá 10 phút tuổi; p95 của tìm kiếm cơ bản vẫn dưới ngưỡng SLO đã thống nhất; chế độ suy giảm không kéo dài quá 30 phút nếu chưa có quyết định vận hành; sau khi dependency ổn định, chức năng gợi ý chỉ được bật lại khi kiểm tra sức khỏe liên tục đạt yêu cầu. Các mốc 10 và 30 phút chỉ là ví dụ để minh họa cách viết yêu cầu, không phải ngưỡng mặc định cho sản phẩm.

## 7. Nối mức suy giảm với RTO, RPO và tính nhất quán dữ liệu

Mức suy giảm mô tả dịch vụ còn làm được gì trong lúc sự cố; RTO và RPO mô tả giới hạn phục hồi sau gián đoạn hoặc mất dữ liệu. Ba yếu tố phải nhất quán với nhau.

- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để đưa dịch vụ trở lại mức hoạt động được chấp nhận. Cần định nghĩa rõ mức hoạt động đó là hành trình nào đã chạy được, SLI nào đã trở lại ngưỡng và phạm vi người dùng nào đã được phục vụ.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường diễn đạt bằng khoảng thời gian dữ liệu có thể bị mất. Cần xác định dữ liệu nào có thể tái tạo, dữ liệu nào phải được bảo toàn và cách đối chiếu các ghi nhận đã xác nhận.

Ví dụ, một hệ thống có thể cho phép tạm dừng cập nhật báo cáo trong 20 phút, nhưng không được làm mất đơn hàng đã xác nhận. Đây là hai yêu cầu khác nhau: báo cáo có thể có độ trễ cập nhật cho phép, trong khi RPO của đơn hàng có thể bằng 0 đối với các giao dịch đã ACK theo hợp đồng. Không nên dùng một RPO chung cho mọi loại dữ liệu nếu mức quan trọng khác nhau.

Trong kiểm thử failover và recovery, cần xác minh:

- Request đang xử lý được hoàn tất, hủy hoặc đưa về trạng thái có thể thử lại một cách xác định.
- Retry và thao tác khôi phục không tạo giao dịch trùng; idempotency key được giữ xuyên suốt quá trình.
- Dữ liệu đọc từ replica hoặc cache tuân theo giới hạn độ mới đã công bố.
- Bản ghi đã xác nhận còn tồn tại sau phục hồi; dữ liệu chưa xác nhận được xử lý theo chính sách rõ ràng.
- Quyền ghi chỉ thuộc về node hợp lệ; không có hai primary cùng ghi hoặc xung đột khi failback.
- Hàng đợi được xử lý hết trong giới hạn, không bỏ sót hoặc xử lý lặp ngoài chính sách.

## 8. Mẫu yêu cầu mức suy giảm có thể chấp nhận

Có thể dùng cấu trúc sau để ghi yêu cầu trước khi triển khai kiểm thử. Các giá trị phải được thay bằng ngưỡng đã thống nhất cho dịch vụ cụ thể.

```yaml
degradation_requirement:
  journey: basic-search
  criticality: core
  trigger:
    signal: recommendation-dependency-timeout-rate
    threshold: "<approved threshold>"
    evaluation_window: "<approved window>"
  degraded_mode:
    disabled_features:
      - personalized-recommendations
    fallback: cached-popular-items
    max_fallback_age: "<approved duration>"
  user_impact:
    affected_scope: "<tenant, region, or request class>"
    max_duration: "<approved duration>"
    minimum_supported_journey: basic-search
  service_objectives:
    success_rate: "<approved SLO>"
    latency_percentile: p95
    latency_limit: "<approved threshold>"
  invariants:
    - authorization_is_always_enforced
    - tenant_isolation_is_preserved
    - no_confirmed_write_is_lost
  recovery:
    rto: "<approved target>"
    rpo: "<approved target>"
    exit_condition: "<health signal stable for approved window>"
  evidence:
    - service_metrics
    - distributed_traces
    - dependency_health_events
    - data_consistency_reconciliation
```

Yêu cầu này có thể chuyển thành tiêu chí kiểm thử:

| Pha kiểm thử | Điều cần chứng minh | Kết quả không đạt |
|---|---|---|
| Baseline | Hành trình và SLI hoạt động đúng trước khi tiêm lỗi | Không có số liệu nền hoặc kết quả nghiệp vụ chưa được xác minh |
| Kích hoạt | Ngưỡng kích hoạt nhận diện đúng lỗi và chuyển chế độ trong thời gian quy định | Chuyển quá muộn, quá sớm hoặc dao động liên tục |
| Suy giảm | Chức năng tùy chọn bị giới hạn; hành trình ưu tiên nằm trong ngưỡng; blast radius không vượt giới hạn | SLI vượt ngưỡng, chức năng cốt lõi bị kéo sập hoặc ảnh hưởng lan rộng |
| An toàn dữ liệu | Invariant, quyền truy cập, idempotency và độ bền được giữ | Dữ liệu sai, lộ dữ liệu, giao dịch trùng hoặc mất ghi đã xác nhận |
| Phục hồi | Dịch vụ trở lại SLO trong RTO và dữ liệu nằm trong RPO | Endpoint hoạt động nhưng SLI, queue hoặc dữ liệu chưa phục hồi |
| Bằng chứng | Có thể dựng lại timeline và xác minh kết quả từ metric/log/trace/đối soát | Chỉ có nhận xét thủ công hoặc thiếu mốc thời gian và dữ liệu đối chiếu |

## 9. Ví dụ thực hành: giới hạn suy giảm trong luồng thanh toán

Giả sử checkout phụ thuộc vào dịch vụ thanh toán bên ngoài. Khi dependency chậm, request có thể hết thời gian chờ trong khi kết quả giao dịch vẫn chưa rõ. Nếu hệ thống tự động gửi lại yêu cầu thanh toán mà không có idempotency, khách hàng có thể bị thu tiền hai lần. Nếu hệ thống báo thất bại ngay dù giao dịch đã thành công ở phía nhà cung cấp, đơn hàng và thanh toán có thể lệch trạng thái.

Một yêu cầu suy giảm phù hợp cần quy định:

1. Khi không nhận được kết quả chắc chắn, giao dịch chuyển sang trạng thái “đang xác minh” hoặc trạng thái tương đương; giao diện thông báo rõ cho người dùng và không khẳng định thành công hay thất bại khi chưa có bằng chứng.
2. Mỗi yêu cầu thanh toán sử dụng idempotency key ổn định. Retry có giới hạn và truy vấn trạng thái giao dịch trước khi tạo thao tác mới.
3. Chức năng không thiết yếu có thể bị tắt để bảo vệ tài nguyên checkout. Hệ thống giới hạn số request đang chờ xác minh và có quy trình xử lý khi hàng đợi đạt ngưỡng.
4. Bản ghi đã được xác nhận phải được bảo toàn theo RPO đã phê duyệt. Các giao dịch chưa rõ kết quả phải được đối soát với nhà cung cấp trước khi đóng trạng thái.
5. Sau khi dependency phục hồi, hệ thống xử lý hàng đợi theo giới hạn tải, kiểm tra đơn hàng và giao dịch khớp nhau, rồi chỉ chuyển về bình thường khi SLI ổn định.

Kịch bản kiểm thử có thể tiêm độ trễ, timeout và mất kết nối phản hồi từ dependency ở các thời điểm khác nhau của giao dịch. Cần đo tỷ lệ checkout hoàn tất, p95/p99, số giao dịch đang xác minh, số lần retry, độ sâu hàng đợi và kết quả đối soát. Bài test không đạt nếu tỷ lệ phản hồi thành công vẫn cao nhưng có giao dịch trùng, mất trạng thái hoặc người dùng nhận thông báo sai.

## 10. Dùng yêu cầu để điều khiển reliability testing

Khi đã có mức suy giảm định lượng, nhóm có thể chọn thử nghiệm phù hợp:

- Dùng **load test và stress test** để tìm ngưỡng mà SLI bắt đầu rời khỏi SLO, xác minh load shedding và ưu tiên tải.
- Dùng **fault injection** để làm chậm hoặc ngắt dependency, kiểm tra timeout, retry budget, fallback và giới hạn blast radius.
- Dùng **soak test** để xác minh chế độ suy giảm kéo dài không làm rò rỉ tài nguyên, tăng queue vô hạn hoặc khiến dữ liệu cache vượt tuổi cho phép.
- Dùng **failover test** để xác minh chuyển vùng/node giữ được quyền ghi hợp lệ, capacity và các hành trình tối thiểu.
- Dùng **recovery test** để đo RTO/RPO, xử lý công việc tồn, đối soát dữ liệu và xác nhận SLI trở lại mục tiêu.

Nên tăng dần cường độ thử nghiệm, ghi baseline, xác định điều kiện dừng và có cách khôi phục. Mỗi lượt cần lưu phiên bản ứng dụng, cấu hình, topology, loại fault, thời điểm, phạm vi người dùng mô phỏng, ngưỡng chấp nhận và bằng chứng thu được. Sau khi thay đổi SLO hoặc chiến lược suy giảm, cần cập nhật lại kịch bản kiểm thử tương ứng.

## 11. Những cách xác định mức suy giảm dễ gây sai lệch

- **Chỉ nói “có degraded mode”.** Nếu không chỉ rõ chức năng nào bị giảm, ngưỡng nào kích hoạt và giới hạn thời gian, nhóm không thể kiểm thử hoặc vận hành nhất quán.
- **Chỉ đo tỷ lệ HTTP 2xx.** Phản hồi có thể nhanh nhưng sai, cũ hoặc không hoàn tất nghiệp vụ. Cần đo kết quả theo hành trình và kiểm tra invariant.
- **Cho phép giảm mọi chức năng như nhau.** Các luồng thanh toán, quyền truy cập và dữ liệu đã xác nhận cần ranh giới an toàn chặt hơn chức năng gợi ý hoặc báo cáo.
- **Không đặt giới hạn cho fallback và queue.** Dữ liệu cache có thể cũ vô hạn; hàng đợi có thể giữ công việc quá hạn hoặc làm cạn dung lượng.
- **Coi failover là phục hồi hoàn tất.** Chuyển traffic thành công chưa chứng minh dữ liệu nhất quán, queue đã xử lý hết hoặc SLI đã trở lại SLO.
- **Không thống nhất chủ sở hữu ngưỡng.** Product, vận hành và kỹ thuật có thể hiểu khác nhau về “chấp nhận được”; mỗi SLI/SLO và invariant cần người chịu trách nhiệm phê duyệt.

Một mức suy giảm có thể chấp nhận phải được diễn đạt thành hành vi có giới hạn và có thể chứng minh: người dùng nào còn làm được việc gì, chất lượng tối thiểu là bao nhiêu, chức năng nào được phép tạm dừng, dữ liệu được phép trễ hoặc mất đến đâu, phạm vi ảnh hưởng tối đa là gì và hệ thống phải trở lại trạng thái nào trong RTO/RPO. Khi các điều kiện này rõ ràng, reliability test có thể kiểm tra được cả khả năng chịu lỗi lẫn giới hạn an toàn của hệ thống.
