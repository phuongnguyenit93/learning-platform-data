# Quy định điều kiện đạt, không đạt và không đủ bằng chứng

Một bài kiểm thử độ tin cậy chỉ có ý nghĩa khi nhóm biết trước kết quả nào được xem là đạt, kết quả nào chứng minh hệ thống không đáp ứng yêu cầu và trường hợp nào chưa đủ dữ liệu để kết luận. Nếu chỉ chạy thử rồi nhìn dashboard để quyết định, nhóm dễ diễn giải kết quả theo cảm tính: một lần chạy không thấy lỗi được coi là thành công, trong khi telemetry có thể bị thiếu; hoặc một cảnh báo thoáng qua bị xem là thất bại dù không ảnh hưởng hành trình người dùng.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tiêu chí cần gắn với SLI/SLO, lỗi dependency, quá tải, chạy dài hạn, fault injection, failover, tính nhất quán dữ liệu và phục hồi theo RTO/RPO. Bài học này hướng dẫn cách quy định ba kết quả **PASS**, **FAIL** và **INCONCLUSIVE** (không đủ bằng chứng), để mỗi kết luận có thể giải thích, tái kiểm chứng và dùng làm cơ sở cải thiện độ tin cậy.

## 1. Ba kết quả và ý nghĩa của chúng

Một test có thể kết thúc theo ba trạng thái:

- **PASS — Đạt:** tất cả điều kiện bắt buộc đã được đo đầy đủ và đều nằm trong giới hạn chấp nhận. Không có invariant quan trọng nào bị vi phạm; bằng chứng đủ tin cậy để hỗ trợ kết luận.
- **FAIL — Không đạt:** ít nhất một điều kiện bắt buộc bị vi phạm với bằng chứng hợp lệ. Ví dụ, p99 vượt SLO trong cửa sổ đã định, một ghi nhận đã ACK bị mất sau failover hoặc dịch vụ không phục hồi trong RTO.
- **INCONCLUSIVE — Không đủ bằng chứng:** không thể xác định đạt hay không đạt vì phép đo, môi trường hoặc lần chạy không hợp lệ/không đầy đủ. Ví dụ, collector ngừng gửi metric, dữ liệu đối soát không có nguồn chuẩn hoặc tải thử nghiệm không đạt mức yêu cầu.

INCONCLUSIVE không có nghĩa hệ thống đã đạt. Nó cũng không tự động chứng minh hệ thống có lỗi. Nó cho biết nhóm chưa có đủ cơ sở để đưa ra một trong hai kết luận kỹ thuật. Cần xác định phần bằng chứng thiếu và quyết định chạy lại hoặc bổ sung phép đo.

| Trạng thái | Điều kiện cốt lõi | Ví dụ |
|---|---|---|
| PASS | Đủ dữ liệu, phép thử hợp lệ, tất cả tiêu chí bắt buộc đạt | Tỷ lệ checkout đúng trong SLO, p99 đạt ngưỡng, không mất ghi đã xác nhận, RTO/RPO đạt |
| FAIL | Có vi phạm tiêu chí bắt buộc được xác minh | Dependency chậm làm p99 vượt giới hạn; một giao dịch bị trùng; phục hồi vượt RTO |
| INCONCLUSIVE | Thiếu dữ liệu hoặc điều kiện thử không hợp lệ nên không thể kết luận | Thiếu trace ở giai đoạn failover; tải thực tế thấp hơn workload mục tiêu; không xác minh được điểm dữ liệu phục hồi |

Không nên dùng trạng thái “PASS có điều kiện” để che một tiêu chí bắt buộc chưa đạt. Nếu có điều kiện ngoại lệ được chủ sở hữu yêu cầu chấp thuận, hãy ghi riêng ngoại lệ, người phê duyệt, phạm vi và thời hạn; kết quả kỹ thuật của tiêu chí vẫn phải được báo đúng.

## 2. Bắt đầu từ giả thuyết có thể kiểm chứng

Trước khi chạy, hãy viết giả thuyết theo cấu trúc:

**Khi** một điều kiện hoặc fault cụ thể xảy ra, **trong** phạm vi và thời lượng xác định, hệ thống **phải** duy trì hành vi nào, **được phép** suy giảm đến giới hạn nào và **phải phục hồi** trong mục tiêu nào.

Ví dụ:

> Khi inventory service tăng latency trong 5 phút ở mức tải checkout đã định, checkout phải giữ tỷ lệ giao dịch hoàn tất đúng trên ngưỡng SLO, p99 không vượt giới hạn đã phê duyệt, không tạo reservation hoặc payment trùng, và trở lại trạng thái bình thường trong thời gian phục hồi mục tiêu sau khi dependency ổn định.

Giả thuyết này cụ thể hơn câu “checkout phải chịu được inventory chậm” vì nó nêu điều kiện, phạm vi, hành vi, chỉ số và ranh giới dữ liệu. Mỗi yếu tố phải được chuyển thành tiêu chí có cách đo rõ ràng.

Một giả thuyết tốt cần có:

1. Hành trình hoặc chức năng người dùng được bảo vệ.
2. Thành phần và fault được tác động, cùng cường độ, thời lượng và phạm vi.
3. Tải nền và dữ liệu thử nghiệm đại diện.
4. SLI/SLO hoặc invariant cần duy trì.
5. Điều kiện phục hồi, RTO/RPO nếu có.
6. Nguồn bằng chứng và quy tắc xác định kết quả.

## 3. Chuyển yêu cầu thành tiêu chí định lượng

Mỗi tiêu chí cần có đơn vị, phạm vi, cửa sổ đo, ngưỡng và nguồn dữ liệu. Tránh những từ như “nhanh”, “ổn định”, “ít lỗi” hoặc “khôi phục đầy đủ” nếu chưa giải thích cách đo.

| Nhóm tiêu chí | Cách diễn đạt đo được | Bằng chứng phù hợp |
|---|---|---|
| Khả dụng/hành trình | Tỷ lệ thao tác hợp lệ hoàn tất đúng trong cửa sổ đo | Request metrics, kết quả nghiệp vụ, synthetic transaction |
| Độ trễ | p95/p99 end-to-end không vượt ngưỡng trong khoảng thời gian xác định | Histogram, client timing, trace |
| Lỗi dependency | Error rate, timeout rate hoặc retry count không vượt giới hạn | Metric theo dependency, log và trace từng attempt |
| Quá tải | Queue depth, thời gian chờ, throughput và mức dùng tài nguyên nằm trong giới hạn | Queue metrics, CPU/memory, connection pool, load generator |
| Tính nhất quán | Không vi phạm invariant; ghi đã ACK còn tồn tại; không có giao dịch trùng | Reconciliation, audit log, transaction ID, idempotency key |
| Độ mới dữ liệu | Tuổi cache/replica không vượt giới hạn cho loại thao tác đó | Data age, version, replication lag |
| Failover | Traffic chuyển và hành trình đạt lại tiêu chí trong thời gian mục tiêu | Timeline, health events, route state, SLI |
| Phục hồi | Dịch vụ trở lại SLO trong RTO và dữ liệu nằm trong RPO | Timestamp, điểm phục hồi, đối soát dữ liệu |

### Phân biệt ngưỡng cứng và ngưỡng thống kê

Một số điều kiện là **invariant cứng**: không được phép vi phạm dù chỉ một lần trong phạm vi thử nghiệm. Ví dụ: không lộ dữ liệu tenant khác, không tạo giao dịch thanh toán trùng hoặc không mất ghi đã xác nhận. Những điều kiện này không nên bị làm mờ bởi tỷ lệ thành công tổng thể.

Các chỉ số như latency, throughput hoặc error rate thường được đánh giá theo cửa sổ và phân phối. Với chúng, cần nêu rõ percentile, số mẫu tối thiểu, thời lượng quan sát và cách xử lý outlier. Một lần p99 cao trong cửa sổ có rất ít request có thể không đại diện; ngược lại, không được loại bỏ một spike hợp lệ chỉ vì nó làm kết quả xấu.

## 4. Định nghĩa PASS

Chỉ kết luận PASS khi tất cả điều kiện sau được đáp ứng:

- Môi trường, phiên bản, cấu hình, topology, dữ liệu và workload phù hợp với kế hoạch đã duyệt.
- Fault được tiêm đúng mục tiêu, cường độ và thời lượng; hoặc điều kiện nền được duy trì như giả thuyết yêu cầu.
- Số mẫu và cửa sổ đo đạt mức tối thiểu đã quy định.
- Tất cả SLI/SLO bắt buộc nằm trong giới hạn, bao gồm các phân nhóm quan trọng như tenant, vùng hoặc endpoint.
- Không có invariant dữ liệu, bảo mật hoặc nghiệp vụ bị vi phạm.
- Các cơ chế bảo vệ và failover hoạt động theo hành vi dự kiến.
- Dịch vụ và dữ liệu phục hồi theo mục tiêu RTO/RPO khi kịch bản yêu cầu.
- Bằng chứng được lưu đầy đủ, có timestamp và có thể liên kết với cùng lần chạy.

PASS là kết luận trong phạm vi điều kiện đã thử. Một lần test đạt không chứng minh hệ thống sẽ luôn an toàn dưới mọi tải, cấu hình hoặc kiểu lỗi. Báo cáo cần nêu rõ phạm vi mà kết luận bao phủ.

## 5. Định nghĩa FAIL

Kết luận FAIL khi có bằng chứng hợp lệ cho thấy ít nhất một tiêu chí bắt buộc không đạt. Các trường hợp thường gặp:

- Error rate hoặc latency vượt SLO trong cửa sổ và phạm vi đã định.
- Fault ở một dependency làm lỗi lan sang hành trình không liên quan vượt giới hạn blast radius.
- Retry không có giới hạn khiến tải tăng dây chuyền hoặc request vượt deadline.
- Queue tăng không kiểm soát, không thể drain sau khi dependency phục hồi hoặc công việc hết hạn vượt chính sách.
- Replica/cache trả dữ liệu cũ vượt giới hạn cho phép.
- Ghi đã xác nhận biến mất sau restart/failover, hoặc có giao dịch/bản ghi trùng.
- Failover không chuyển traffic đúng, tạo split-brain hoặc không bảo toàn quyền ghi.
- Dịch vụ không trở lại tiêu chí trong RTO hoặc điểm dữ liệu phục hồi vi phạm RPO.
- Một invariant bảo mật, cách ly tenant hoặc tính toàn vẹn bị vi phạm.

Một lỗi hiếm vẫn là FAIL nếu nó vi phạm điều kiện bắt buộc và đã được xác minh. Không được bỏ qua một lỗi dữ liệu nghiêm trọng chỉ vì tỷ lệ lỗi tổng thể thấp hoặc lần chạy sau không tái hiện được.

Khi FAIL, ghi lại tiêu chí vi phạm, giá trị quan sát, ngưỡng, thời điểm, phạm vi, trace/log/metric liên quan và tác động nghiệp vụ. Nếu có nhiều lỗi, nhóm chúng theo nguyên nhân hoặc chuỗi lan truyền nhưng giữ nguyên từng bằng chứng.

## 6. Khi nào phải kết luận INCONCLUSIVE

INCONCLUSIVE phù hợp khi chất lượng bằng chứng không đủ để xác định tiêu chí có đạt hay không. Một số tình huống điển hình:

- **Thiếu telemetry:** metrics bị mất, timestamp không đồng bộ, trace không liên kết được hoặc collector ngừng hoạt động trong giai đoạn quan trọng.
- **Không có nguồn chuẩn:** không thể đối soát dữ liệu sau failover hoặc không xác định được các thao tác đã ACK trước sự cố.
- **Workload không hợp lệ:** load generator không đạt tốc độ đến mục tiêu, bị nghẽn CPU/mạng hoặc không tạo đủ số mẫu.
- **Fault không được kích hoạt đúng:** dependency không thực sự chậm/ngắt, fault bị tiêm sai node hoặc thời lượng quá ngắn so với kịch bản.
- **Môi trường sai lệch:** topology, phiên bản, cấu hình hoặc dependency khác với điều kiện đã yêu cầu mà ảnh hưởng đến kết luận.
- **Lần chạy bị gián đoạn ngoài phạm vi:** hạ tầng test dừng do nguyên nhân độc lập khiến không quan sát được phần cần đánh giá.
- **Cửa sổ quan sát chưa đủ:** soak test kết thúc trước chu kỳ batch/backup hoặc chưa đủ thời gian để xác nhận phục hồi ổn định.

Không dùng INCONCLUSIVE nếu đã có bằng chứng rõ ràng về một vi phạm bắt buộc. Ví dụ, nếu một ghi đã ACK bị mất và có thể đối chiếu với nguồn chuẩn, kết quả là FAIL dù telemetry latency bị thiếu. Nếu cùng một lần chạy vừa có vi phạm đã xác minh vừa thiếu một số metric khác, kết luận tổng thể vẫn là FAIL; ghi rõ phần bằng chứng còn thiếu như giới hạn bổ sung.

Khi INCONCLUSIVE, báo chính xác điều gì chưa biết, vì sao không thể kết luận, dữ liệu nào thiếu và điều kiện tối thiểu để chạy lại. Không chuyển nó thành PASS chỉ vì không quan sát thấy lỗi.

## 7. Phân biệt lỗi sản phẩm với lỗi của phép thử

Không phải mọi lần chạy thất bại đều chứng minh sản phẩm lỗi. Cần kiểm tra tính hợp lệ của phép thử trước khi diễn giải:

| Hiện tượng | Cách phân loại |
|---|---|
| Sản phẩm vi phạm SLO khi workload và telemetry hợp lệ | FAIL |
| Sản phẩm làm mất ghi đã ACK, được xác minh từ nguồn chuẩn | FAIL |
| Load generator không đạt tốc độ yêu cầu do chính máy phát tải nghẽn | INCONCLUSIVE; sửa tải thử rồi chạy lại |
| Fault injection không tác động đúng dependency mục tiêu | INCONCLUSIVE; sửa điểm tiêm lỗi |
| Metrics mất trong thời gian failover, không có nguồn thay thế để xác minh | INCONCLUSIVE nếu không có vi phạm khác đã xác minh |
| Metrics mất nhưng đối soát xác nhận dữ liệu bị mất | FAIL; telemetry thiếu là giới hạn bổ sung |
| Một request bị lỗi do đầu vào test không hợp lệ ngoài phạm vi SLI | Loại khỏi mẫu nếu quy tắc đã định trước; nếu không thể xác định phạm vi thì INCONCLUSIVE |

Phải phân biệt rõ **test harness failure** (lỗi của công cụ hoặc môi trường test) với **system failure** (lỗi của hệ thống được kiểm thử). Lưu log của load generator, injector, collector và hệ thống mục tiêu để xác định nguồn phát sinh.

## 8. Thiết kế bằng chứng đủ mạnh

Bằng chứng tốt phải có thể trả lời: điều gì đã xảy ra, xảy ra ở đâu, vào lúc nào, ảnh hưởng đến ai, phép đo nào xác nhận và kết quả được so sánh với tiêu chí nào.

Một bộ bằng chứng reliability thường gồm:

- **Thông tin lần chạy:** run ID, phiên bản ứng dụng, cấu hình, topology, dữ liệu, workload và người/tiến trình khởi chạy.
- **Timeline:** thời điểm bắt đầu fault, thời điểm phát hiện, mitigation, failover, service restore và data recovery.
- **Metrics:** error rate, success rate, p95/p99, throughput, queue depth, tài nguyên, dependency latency và replication lag.
- **Logs/traces:** correlation ID, request ID, span, node/instance, retry attempt và lỗi cụ thể.
- **Bằng chứng dữ liệu:** transaction ID, idempotency key, sequence, checksum, đối soát nguồn/đích và trạng thái đã ACK.
- **Bằng chứng phục hồi:** queue drain, replica catch-up, quyền ghi hợp lệ, SLI trở lại ngưỡng và xác nhận RTO/RPO.

Không phải mọi kịch bản đều cần mọi loại dữ liệu. Chọn bộ bằng chứng theo giả thuyết, nhưng phải có ít nhất một nguồn độc lập để xác minh kết quả quan trọng khi có rủi ro dữ liệu. Chẳng hạn, không chỉ dựa vào log do chính consumer ghi để chứng minh event đã được lưu bền vững.

### Chất lượng bằng chứng

Kiểm tra các đặc tính sau:

1. **Đầy đủ:** có dữ liệu cho toàn bộ cửa sổ cần đánh giá, bao gồm trước, trong và sau fault.
2. **Nhất quán thời gian:** timestamp đồng bộ hoặc có thể quy đổi để dựng timeline chính xác.
3. **Liên kết được:** run ID, correlation ID, transaction ID hoặc partition giúp nối các nguồn dữ liệu.
4. **Đại diện:** workload và số mẫu phản ánh đúng phạm vi đã cam kết.
5. **Có thể truy xuất:** dữ liệu gốc hoặc báo cáo được lưu để người khác kiểm tra lại.
6. **Độc lập khi cần:** phép đối soát không chỉ dựa vào chính thành phần có khả năng gây sai lệch.

## 9. Xác định cửa sổ, số lần chạy và độ tin cậy thống kê

Một kết quả quan sát trong thời gian ngắn có thể không đại diện cho hành vi dài hạn. Chọn cửa sổ theo failure mode:

- Với lỗi timeout hoặc connection reset ngắn, cần đủ request để đo tỷ lệ lỗi và phản ứng retry.
- Với lỗi theo chu kỳ, cần chạy qua nhiều chu kỳ batch, backup, token rotation hoặc autoscaling.
- Với soak test, cần đủ lâu để quan sát xu hướng tích lũy như memory leak, queue growth và replication lag.
- Với failover, cần quan sát từ trước khi tiêm fault đến sau khi service và dữ liệu ổn định.

Số lần lặp cần được quy định dựa trên độ biến thiên, tần suất lỗi dự kiến và mức rủi ro. Một lần chạy PASS không chứng minh xác suất lỗi hiếm bằng không. Nếu không thấy failure trong (n) lần thử độc lập, không thể kết luận failure không tồn tại; kết quả chỉ giới hạn khả năng quan sát trong các điều kiện đã thử. Khi dùng phân tích thống kê, ghi rõ giả định độc lập và cách tính khoảng tin cậy.

Với latency percentile, ghi số mẫu và histogram; với error rate, ghi tử số/mẫu số; với incident, ghi quy tắc gộp; với downtime, ghi mốc bắt đầu/kết thúc. Tránh lấy trung bình các percentile của từng node để suy ra percentile toàn hệ thống. Dùng histogram tương thích hoặc dữ liệu quan sát đã gộp đúng cách.

## 10. Điều kiện dừng và xử lý an toàn

Trước khi tiêm lỗi, xác định điều kiện dừng để giới hạn tác động:

- Error rate hoặc latency vượt ngưỡng dừng an toàn đã phê duyệt.
- Ảnh hưởng lan ra tenant, vùng hoặc hành trình ngoài phạm vi thử nghiệm.
- Có dấu hiệu mất dữ liệu, giao dịch trùng, vi phạm quyền truy cập hoặc split-brain.
- Tài nguyên của môi trường thử nghiệm hoặc hệ thống dùng chung vượt giới hạn.
- Hệ thống quan sát mất khả năng theo dõi trạng thái quan trọng.
- Fault injector hoặc load generator hoạt động sai phạm vi.

Khi điều kiện dừng xảy ra, ngừng tiêm lỗi/tải theo quy trình, khôi phục trạng thái an toàn và giữ lại bằng chứng. Không xóa dữ liệu thử hoặc reset môi trường trước khi lưu các ID và trạng thái cần đối soát. Nếu điều kiện dừng là do hệ thống vi phạm một tiêu chí bắt buộc và bằng chứng đủ, kết quả là FAIL; nếu thử nghiệm phải dừng vì harness hoặc telemetry không hợp lệ mà không có vi phạm sản phẩm đã xác minh, kết quả có thể là INCONCLUSIVE.

## 11. Ví dụ thực hành: failover database và xác định kết quả

Giả sử một dịch vụ đặt hàng có primary database và replica dự phòng. Nhóm muốn kiểm tra khi primary mất kết nối, hệ thống chuyển sang replica trong RTO đã phê duyệt, không mất ghi đã ACK ngoài RPO và không tạo đơn trùng.

Trước khi chạy, thống nhất:

- Hành trình: tạo đơn hàng hợp lệ.
- Tải: tốc độ request và số lượng giao dịch đồng thời.
- Fault: làm primary mất kết nối trong môi trường test.
- SLI: tỷ lệ tạo đơn thành công đúng và p99 end-to-end.
- Invariant: mỗi idempotency key chỉ tạo một đơn; mọi ghi đã ACK phải tồn tại sau phục hồi theo yêu cầu RPO.
- Recovery: thời điểm service restore, queue drain và replica ổn định.
- Bằng chứng: request ID, transaction ID, database log, failover events, metrics, traces và reconciliation.

Ba kết quả có thể xảy ra:

**Trường hợp A — PASS:** fault được xác nhận đã tác động đúng primary; telemetry đầy đủ; p99 và tỷ lệ tạo đơn nằm trong ngưỡng; mọi ghi đã ACK được đối soát; không có đơn trùng; service restore trong RTO và điểm dữ liệu nằm trong RPO.

**Trường hợp B — FAIL:** một giao dịch đã ACK không còn sau failover, dù p99 và error rate đạt. Vi phạm durability là tiêu chí bắt buộc nên kết quả tổng thể là FAIL.

**Trường hợp C — INCONCLUSIVE:** load generator bị ngắt trước khi tạo đủ tải hoặc không có nguồn chuẩn để xác minh các ghi đã ACK; không có vi phạm khác được xác minh. Chưa thể kết luận về hiệu năng hoặc durability; cần sửa harness/đối soát và chạy lại.

Ví dụ này cho thấy trạng thái tổng thể phải phản ánh tiêu chí quan trọng nhất đã được xác minh. Một vài chỉ số tốt không bù được invariant bị vi phạm; thiếu bằng chứng cũng không thể được xem là đạt.

## 12. Mẫu tiêu chí và kết quả cho một reliability experiment

Mẫu dưới đây giúp nhóm ghi điều kiện trước khi chạy và phân loại kết quả sau khi thu bằng chứng. Thay placeholder bằng mục tiêu được chủ dịch vụ phê duyệt.

```yaml
reliability_experiment:
  name: database-primary-failover
  hypothesis: acknowledged_orders_survive_failover
  scope:
    journey: create-order
    environment: approved-test-environment
    workload: approved_rate_and_duration
  injected_fault:
    target: primary-database
    condition: controlled_connection_loss
  acceptance_criteria:
    - metric: order_success_rate
      operator: ">="
      threshold: approved_slo
    - metric: end_to_end_p99
      operator: "<="
      threshold: approved_latency_limit
    - metric: acknowledged_order_loss_count
      operator: "=="
      threshold: 0
    - metric: service_restore_time
      operator: "<="
      threshold: approved_rto
    - metric: recovery_point_loss
      operator: "<="
      threshold: approved_rpo
  evidence_required:
    - workload_run_log
    - service_metrics_and_traces
    - failover_timeline
    - acknowledged_order_ledger
    - post_recovery_reconciliation
  inconclusive_if:
    - load_generator_did_not_reach_target
    - required_telemetry_missing
    - recovery_source_of_truth_unavailable
  stop_if:
    - out_of_scope_tenant_impacted
    - confirmed_data_integrity_violation
    - test_environment_safety_limit_exceeded
  result: pending
  result_reason: pending
```

Sau khi chạy, báo cáo nên lưu:

| Trường | Nội dung |
|---|---|
| Result | PASS, FAIL hoặc INCONCLUSIVE |
| Criteria | Từng tiêu chí, ngưỡng và giá trị quan sát |
| Evidence | Link hoặc ID tới metrics, logs, traces và báo cáo đối soát |
| Validity | Workload, fault, môi trường và cửa sổ có hợp lệ không |
| Impact | Hành trình, tenant, vùng, dữ liệu và thời lượng bị ảnh hưởng |
| Recovery | Service restore, data recovery, RTO và RPO |
| Follow-up | Nguyên nhân, hành động sửa hoặc điều kiện cần để chạy lại |

## 13. Những sai lầm khi kết luận kết quả

- **Không thấy lỗi nên kết luận PASS.** Có thể fault chưa được kích hoạt, số mẫu quá ít hoặc detector bị mất dữ liệu.
- **Một tiêu chí không đạt nhưng tổng thể vẫn PASS.** Tiêu chí bắt buộc và invariant không được bù trừ bằng các chỉ số khác.
- **Thiếu telemetry nhưng xem là PASS.** Thiếu bằng chứng cần thiết phải được ghi INCONCLUSIVE nếu chưa có vi phạm khác đã xác minh.
- **Mọi lần chạy không hoàn tất đều là FAIL.** Cần phân biệt system failure với test harness failure; lần chạy không hợp lệ có thể INCONCLUSIVE.
- **Chạy lại đến khi có kết quả đẹp.** Phải giữ tất cả lần chạy, lý do chạy lại và quy tắc chọn mẫu; không được bỏ lần FAIL hợp lệ.
- **Không định nghĩa cửa sổ và số mẫu.** Kết quả không thể so sánh hoặc tái lập.
- **Đóng incident khi endpoint trả lời lại.** Cần xác minh SLI, queue, replica, dữ liệu và invariant đã phục hồi.
- **Dùng ngoại lệ không có người phê duyệt.** Mọi ngoại lệ cần chủ sở hữu, phạm vi, lý do và thời hạn rõ ràng.

Một kết luận reliability test đáng tin cậy phải nối được giả thuyết với điều kiện thử, tiêu chí định lượng và bằng chứng quan sát. PASS cho biết tất cả yêu cầu trong phạm vi đã được chứng minh; FAIL chỉ ra tiêu chí bắt buộc bị vi phạm; INCONCLUSIVE xác định rõ phần chưa thể biết và điều kiện cần bổ sung. Quy tắc này giúp nhóm đưa ra quyết định nhất quán, tránh đánh giá quá lạc quan và tập trung đúng vào những khoảng trống độ tin cậy cần xử lý.
