# Xác định điều kiện giữ nguyên, tiếp tục, tạm dừng và hủy

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, phát hành tăng dần (progressive delivery) đưa phiên bản mới đến production theo từng giai đoạn có kiểm soát. Sau mỗi giai đoạn, nhóm cần quyết định giữ nguyên mức tiếp xúc hiện tại, tiếp tục mở rộng, tạm dừng quy trình hay hủy bản phát hành. Quyết định phải dựa trên dữ liệu quan sát, điều kiện sức khỏe và mức rủi ro đã thống nhất trước.

Bốn hành động này có mục đích khác nhau. **Giữ nguyên** duy trì tỷ lệ traffic hiện tại để thu thập thêm bằng chứng. **Tiếp tục** xác nhận các điều kiện đạt và chuyển sang giai đoạn tiếp theo. **Tạm dừng** đóng băng tiến trình tự động hoặc thủ công để điều tra, trong khi quyết định về traffic hiện tại được xử lý riêng. **Hủy** kết thúc lần phát hành và đưa dịch vụ về trạng thái ổn định theo runbook. Nếu không phân biệt rõ, nhóm có thể tăng traffic khi chưa đủ bằng chứng hoặc giữ canary đang gây hại quá lâu.

## 1. Bốn quyết định tại mỗi checkpoint

Một đợt Canary có thể đi qua các mức 1%, 5%, 10%, 25%, 50% và 100%. Sau mỗi bước, hệ thống thu thập metric và đánh giá các guardrail. Người chịu trách nhiệm chọn một trong bốn hướng:

| Quyết định | Ý nghĩa | Traffic của phiên bản mới | Trạng thái rollout |
|---|---|---|---|
| **Giữ nguyên (Hold)** | Mức hiện tại chưa cho thấy vấn đề nghiêm trọng nhưng cần thêm thời gian hoặc mẫu đo | Giữ nguyên tỷ lệ đang chạy | Vẫn ở checkpoint hiện tại, tiếp tục quan sát |
| **Tiếp tục (Continue / Promote)** | Tất cả điều kiện bắt buộc đã đạt, bằng chứng đủ tin cậy | Tăng lên tỷ lệ hoặc giai đoạn tiếp theo | Tiếp tục rollout |
| **Tạm dừng (Pause)** | Có điều chưa rõ, tín hiệu bất thường hoặc phụ thuộc vận hành cần điều tra | Quyết định riêng: giữ nguyên nếu an toàn hoặc giảm/chuyển về stable nếu cần | Đóng băng việc tạo thêm bước hoặc tăng tỷ lệ |
| **Hủy (Abort)** | Có bằng chứng bản phát hành không an toàn hoặc vi phạm guardrail nghiêm trọng | Chuyển traffic khỏi phiên bản mới về stable theo runbook | Kết thúc lần phát hành, thực hiện rollback/cleanup phù hợp |

### 1.1. Giữ nguyên — chờ thêm bằng chứng

Chọn Hold khi số liệu hiện tại vẫn nằm trong vùng chấp nhận được nhưng chưa đủ cơ sở để tăng mức tiếp xúc. Ví dụ: tỷ lệ lỗi chưa vượt ngưỡng nhưng số request còn thấp; độ trễ có dao động nhưng chưa rõ xu hướng; một nhóm người dùng chưa trải qua chu kỳ nghiệp vụ đầy đủ; hoặc metric quan trọng mới có vài phút dữ liệu.

Trong trạng thái này, canary tiếp tục nhận tỷ lệ traffic hiện tại. Nhóm không tăng phần trăm và không thay đổi phiên bản. Người quan sát tiếp tục thu thập số liệu đến khi đạt cỡ mẫu hoặc thời gian tối thiểu. Hold là một quyết định chủ động để giảm bất định, không phải dấu hiệu rollout bị lỗi.

Ví dụ: canary đang nhận 5% request. Error rate là 0,12%, stable là 0,10%, chưa vượt ngưỡng đã định; tuy nhiên chỉ có 300 request canary trong cửa sổ đo. Nhóm giữ 5% để thu thập thêm mẫu trước khi quyết định tăng lên 10%.

### 1.2. Tiếp tục — mở rộng mức tiếp xúc

Chọn Continue/Promote khi mọi guardrail bắt buộc đều đạt, dữ liệu đủ đại diện và không có cảnh báo chưa được giải quyết. Nhóm tăng tỷ lệ traffic hoặc chuyển sang bước tiếp theo, chẳng hạn từ 5% lên 10%.

Trước khi tiếp tục, xác nhận:

- Error rate, latency và các chỉ số quan trọng nằm trong ngưỡng.
- Số request hoặc user đủ lớn để đánh giá với mức tin cậy mong muốn.
- Không có lỗi nghiêm trọng, sai lệch dữ liệu hoặc suy giảm chỉ số nghiệp vụ.
- Canary còn đủ CPU, memory, connection pool và năng lực xử lý cho mức traffic tiếp theo.
- Stable và canary vẫn tương thích với database, API, message và các dịch vụ dùng chung.
- Dashboard, alert và người trực tiếp theo dõi vẫn sẵn sàng.

Tiếp tục không có nghĩa là bỏ qua quan sát. Sau khi tăng tỷ lệ, nhóm bắt đầu cửa sổ đo mới và đánh giá lại ở checkpoint tiếp theo.

### 1.3. Tạm dừng — đóng băng tiến trình để điều tra

Chọn Pause khi nhóm không thể đưa ra quyết định an toàn vì thiếu dữ liệu, hệ thống quan sát gặp lỗi, phụ thuộc bên ngoài đang bất ổn hoặc có dấu hiệu bất thường cần người có chuyên môn xác minh. Ví dụ: dashboard không nhận metric từ canary; database đang có sự cố độc lập; rollout controller không cập nhật đúng trọng số; hoặc người chịu trách nhiệm phê duyệt/ứng phó không thể tiếp tục giám sát.

Pause là hành động đóng băng tiến trình phát hành: không tăng tỷ lệ, không triển khai thêm batch và không tự động chuyển sang checkpoint mới. Việc giữ traffic ở mức hiện tại hay giảm về stable là một quyết định an toàn riêng. Nếu canary vẫn trong ngưỡng và vấn đề chỉ nằm ở khả năng quan sát, có thể giữ traffic để thu thập bằng chứng sau khi khôi phục telemetry. Nếu có nguy cơ tác động người dùng, hãy giảm traffic hoặc chuyển về stable ngay cả khi rollout đang ở trạng thái pause.

Pause khác Hold ở chỗ Hold là quyết định bình thường tại checkpoint để chờ thêm dữ liệu trong khi canary tiếp tục hoạt động theo kế hoạch. Pause là trạng thái đóng băng quy trình do có vấn đề cần xử lý; cần ghi rõ nguyên nhân, người phụ trách và điều kiện để resume hoặc abort.

### 1.4. Hủy — kết thúc lần phát hành

Chọn Abort khi có bằng chứng cho thấy phiên bản mới không an toàn hoặc vi phạm guardrail không thể chấp nhận. Ví dụ: lỗi thanh toán hoặc giao dịch tăng mạnh, dữ liệu bị ghi sai, có lỗ hổng bảo mật, error rate vượt ngưỡng nghiêm trọng, latency làm vi phạm SLO, hoặc canary gây quá tải dependency dùng chung.

Hủy nghĩa là dừng rollout, đưa traffic khỏi phiên bản mới và khôi phục trạng thái ứng dụng ổn định theo runbook. Tùy công cụ, nhóm có thể chuyển weight về 0 cho canary, đổi route về stable, rollback Deployment/ReplicaSet hoặc khôi phục môi trường Blue. Sau khi traffic đã rời canary, có thể scale phiên bản mới về 0 hoặc giữ lại để điều tra, tùy yêu cầu thu thập bằng chứng.

Abort ứng dụng không tự hoàn tác database migration, message đã phát, file đã ghi hoặc side effect bên ngoài. Cần kiểm tra dữ liệu và thực hiện kế hoạch phục hồi riêng trước khi tuyên bố dịch vụ đã khôi phục.

## 2. Xây dựng guardrail trước khi phát hành

Guardrail là điều kiện định lượng hoặc định tính dùng để quyết định có được tiếp tục hay phải giữ, tạm dừng hoặc hủy. Không nên đợi đến khi canary đã có lỗi mới nghĩ ra ngưỡng. Hãy thống nhất guardrail trước khi bắt đầu, gắn mỗi guardrail với nguồn metric, cửa sổ đo, người chịu trách nhiệm và hành động tương ứng.

### 2.1. Nhóm chỉ số cần theo dõi

| Nhóm | Chỉ số ví dụ | Điều cần phát hiện |
|---|---|---|
| Độ tin cậy | Tỷ lệ 5xx, timeout, exception, retry | Phiên bản mới tạo thêm lỗi hoặc không hoàn thành request |
| Hiệu năng | p50, p95, p99 latency, throughput | Request chậm hơn hoặc năng lực giảm |
| Tài nguyên | CPU, memory, throttling, restart, concurrency | Canary quá tải hoặc gây áp lực lên node |
| Dependency | Database latency, connection pool, queue lag, cache hit rate | Phiên bản mới gây tải hoặc lỗi lan sang hệ thống phụ thuộc |
| Nghiệp vụ | Thanh toán thành công, tạo đơn, đăng nhập, hoàn tất job | Hệ thống kỹ thuật có vẻ khỏe nhưng kết quả kinh doanh sai |
| Dữ liệu và bảo mật | Vi phạm schema, dữ liệu sai, truy cập bất thường, audit event | Rủi ro không thể chấp nhận dù tỷ lệ lỗi thấp |

Nên phân biệt metric của canary và stable. So sánh hai nhóm trong cùng thời gian giúp giảm ảnh hưởng của thay đổi tải nền, chiến dịch kinh doanh hoặc sự cố chung. Với chỉ số nghiệp vụ, cần kiểm tra theo cohort và loại giao dịch để tránh che khuất lỗi ở một luồng nhỏ nhưng quan trọng.

### 2.2. Ngưỡng tuyệt đối và ngưỡng tương đối

Ngưỡng tuyệt đối đặt giới hạn trực tiếp, ví dụ error rate không vượt 0,5%. Ngưỡng tương đối so sánh canary với stable, ví dụ p95 latency của canary không cao hơn stable quá 20%.

Có thể biểu diễn mức chênh lệch lỗi:

\[
\Delta Error = ErrorRate_{canary}-ErrorRate_{stable}
\]

Và tỷ lệ độ trễ:

\[
LatencyRatio=\frac{p95_{canary}}{p95_{stable}}
\]

Ví dụ, stable có error rate 0,10%, canary có 0,14%; chênh lệch là 0,04 điểm phần trăm. Nếu p95 của stable là 200 ms và canary là 220 ms, latency ratio là 1,10, tức canary cao hơn 10%. Nhóm cần đánh giá các giá trị này theo SLO và chính sách rủi ro của dịch vụ, không áp dụng một con số chung cho mọi hệ thống.

Nên kết hợp cả hai loại ngưỡng. Nếu cả stable và canary cùng tăng lỗi do database chung, so sánh tương đối có thể không phát hiện mức suy giảm tuyệt đối. Ngược lại, nếu stable ổn định nhưng canary tăng lỗi nhẹ, so sánh tương đối có thể phát hiện khác biệt mà ngưỡng tuyệt đối chưa chạm.

### 2.3. Guardrail cứng và tín hiệu mềm

- **Guardrail cứng (hard stop):** dữ liệu sai, lỗi bảo mật nghiêm trọng, giao dịch sai, vi phạm SLO ở mức nghiêm trọng hoặc ngưỡng lỗi đã xác định là không thể chấp nhận. Khi xảy ra, dừng tăng tỷ lệ và thường phải giảm traffic hoặc Abort theo runbook.
- **Tín hiệu mềm (soft signal):** độ trễ dao động nhẹ, mẫu chưa đủ, metric chưa ổn định hoặc một cảnh báo chưa xác định nguyên nhân. Tùy mức độ, có thể Hold hoặc Pause để điều tra.

Không nên để điểm trung bình che giấu lỗi nghiêm trọng. Một sự cố rò rỉ dữ liệu hoặc ghi sai giao dịch cần kích hoạt hành động khẩn cấp dù error rate tổng thể vẫn thấp.

## 3. Cỡ mẫu và cửa sổ quan sát

Tỷ lệ lỗi chỉ có ý nghĩa khi có đủ số request hoặc giao dịch. Nếu canary nhận 1% traffic của dịch vụ có 100 request trong một phút, số mẫu rất nhỏ. Không thấy lỗi trong vài request không chứng minh phiên bản mới an toàn.

Trước khi phát hành, cần quy định:

- **Cửa sổ tối thiểu:** khoảng thời gian nhỏ nhất phải quan sát ở mỗi checkpoint.
- **Cỡ mẫu tối thiểu:** số request, session hoặc giao dịch cần có trước khi kết luận.
- **Chu kỳ nghiệp vụ:** thời gian cần để các luồng quan trọng diễn ra, ví dụ thanh toán, xử lý batch hoặc đồng bộ dữ liệu.
- **Độ trễ của metric:** thời gian từ lúc request xảy ra đến khi dashboard hoặc hệ thống phân tích nhận dữ liệu.
- **Điều kiện kết thúc:** đạt cả thời gian và cỡ mẫu, hoặc có hard stop khiến phải hành động sớm.

Ví dụ, nhóm có thể yêu cầu ít nhất 10 phút và 5.000 request canary ở một bước. Đây chỉ là giá trị minh họa; hệ thống lưu lượng thấp, nghiệp vụ chạy theo giờ hoặc rủi ro cao có thể cần cửa sổ dài hơn và cỡ mẫu khác. Không tăng traffic chỉ vì hết giờ nếu số mẫu chưa đạt.

Với chỉ số có tần suất thấp như chargeback hoặc lỗi đồng bộ ban đêm, cần quan sát theo chu kỳ phù hợp. Một Canary chạy 15 phút không thể kết luận an toàn cho một job chỉ chạy mỗi ngày.

## 4. Ma trận quyết định tại checkpoint

Ma trận dưới đây là mẫu để nhóm thống nhất trước khi phát hành. Ngưỡng thực tế phải được điền theo SLO, baseline và mức rủi ro của dịch vụ.

| Tình huống quan sát | Quyết định ưu tiên | Hành động tiếp theo |
|---|---|---|
| Guardrail đạt, đủ cỡ mẫu và đủ cửa sổ, metric nghiệp vụ ổn định | Tiếp tục | Tăng traffic một bước, mở cửa sổ quan sát mới |
| Metric trong ngưỡng nhưng chưa đủ mẫu hoặc chưa qua chu kỳ nghiệp vụ | Giữ nguyên | Duy trì tỷ lệ hiện tại và thu thập thêm dữ liệu |
| Metric thiếu, dashboard lỗi, kết quả giữa các nguồn mâu thuẫn | Tạm dừng | Đóng băng rollout, khôi phục telemetry và xác minh mẫu số |
| Dependency chung gặp sự cố, chưa xác định được tác động lên canary | Tạm dừng | Ngừng tăng traffic; giữ hoặc giảm tỷ lệ theo đánh giá rủi ro |
| Lỗi canary tăng nhẹ nhưng chưa vượt hard threshold, nguyên nhân chưa rõ | Giữ nguyên hoặc tạm dừng | Không tăng tỷ lệ; điều tra trong thời hạn đã định |
| Hard guardrail bị vi phạm, dữ liệu sai hoặc sự cố bảo mật | Hủy | Chuyển traffic về stable, rollback và kích hoạt ứng phó sự cố |
| Stable và canary cùng vi phạm SLO do sự cố hạ tầng chung | Tạm dừng rollout | Xử lý sự cố chung; không kết luận riêng về chất lượng phiên bản mới |
| Canary ổn định nhưng năng lực không đủ cho bước traffic kế tiếp | Giữ nguyên hoặc tạm dừng | Tăng capacity, kiểm thử tải rồi đánh giá lại |

Nếu một điều kiện hard stop xuất hiện, nó có quyền ưu tiên cao hơn các tín hiệu mềm. Nếu có nhiều điều kiện cùng lúc, chọn hành động bảo vệ người dùng và dữ liệu trước, sau đó mới tối ưu tiến độ phát hành.

## 5. Quy trình ra quyết định và quyền hạn

Trước khi phát hành, cần xác định ai theo dõi, ai đề xuất quyết định và ai có quyền phê duyệt. Với dịch vụ nhỏ, một người có thể kiêm nhiều vai trò; với dịch vụ quan trọng, nên có người quan sát độc lập và người điều phối sự cố.

| Vai trò | Trách nhiệm trong checkpoint |
|---|---|
| Release Owner | Tổng hợp trạng thái, xác nhận các điều kiện đã định và ghi lại quyết định |
| Implementer / Operator | Thay đổi trọng số, pause/resume controller hoặc thực hiện rollback theo quyền được giao |
| Approver / Service Owner | Phê duyệt tăng mức tiếp xúc hoặc quyết định vượt phạm vi đã duyệt |
| Observer / SRE | Theo dõi dashboard, kiểm tra metric và cảnh báo bất thường |
| Incident Commander | Điều phối khi có sự cố, yêu cầu dừng hoặc hủy theo runbook và phân công xử lý |

Một quy trình checkpoint có thể gồm:

1. Observer xác nhận metric đã cập nhật và cửa sổ đo/cỡ mẫu đã đạt.
2. Release Owner so sánh canary với stable, kiểm tra hard guardrail, soft signal và chỉ số nghiệp vụ.
3. Implementer xác nhận trạng thái rollout, tỷ lệ traffic thực tế và năng lực còn lại.
4. Release Owner đề xuất Hold, Continue, Pause hoặc Abort; Approver xác nhận khi chính sách yêu cầu.
5. Implementer thực hiện hành động, thông báo kết quả và xác minh cấu hình traffic sau thay đổi.
6. Observer bắt đầu cửa sổ đo mới hoặc theo dõi phục hồi; Release Owner ghi lại quyết định và thời điểm.

Không nên yêu cầu chờ phê duyệt mới để thực hiện hard stop đã được ủy quyền trong runbook. Khi phát hiện dữ liệu sai, lộ dữ liệu hoặc ảnh hưởng nghiêm trọng, người trực có quyền dừng tăng traffic và kích hoạt hành động khẩn cấp theo quy trình.

## 6. Điều khiển rollout trên Kubernetes và cloud

### 6.1. Tách điều khiển traffic khỏi trạng thái rollout

Trong progressive delivery, có ít nhất hai lớp điều khiển:

- **Rollout controller:** quản lý việc tạo phiên bản mới, replica, checkpoint và tiến trình triển khai.
- **Traffic router:** quyết định request nào đến stable và request nào đến canary.

Hai lớp này có thể được tích hợp trong một công cụ hoặc vận hành riêng. Pause rollout không nhất thiết tự chuyển traffic về stable. Tương tự, đặt weight canary về 0 không nhất thiết xóa Pod canary hoặc dừng controller. Runbook phải nêu rõ lệnh hoặc thao tác cho từng lớp.

Kubernetes Deployment tiêu chuẩn hỗ trợ pause và resume quá trình rollout, nhưng không tự cung cấp weighted traffic theo request. Để triển khai Canary có điều khiển traffic, có thể dùng ingress controller, Gateway API implementation, service mesh hoặc controller progressive delivery như Argo Rollouts/Flagger. Hãy kiểm tra tính năng của controller và phiên bản đang sử dụng.

### 6.2. Hành động tương ứng

| Quyết định | Rollout controller | Traffic router | Theo dõi |
|---|---|---|---|
| Giữ nguyên | Không promote sang bước tiếp theo | Giữ weight hiện tại | Tiếp tục đo ở checkpoint hiện tại |
| Tiếp tục | Promote hoặc cho phép bước kế tiếp | Tăng weight theo kế hoạch | Mở cửa sổ đo mới |
| Tạm dừng | Pause/freeze controller | Giữ nguyên hoặc giảm weight theo mức rủi ro | Điều tra, xác minh điều kiện resume |
| Hủy | Abort/stop rollout, rollback revision hoặc scale phiên bản mới theo runbook | Đưa weight canary về 0 hoặc route toàn bộ về stable | Xác nhận stable khỏe và dữ liệu an toàn |

Ví dụ thao tác Kubernetes native để tạm dừng một Deployment rollout:

```bash
kubectl rollout pause deployment/checkout
kubectl rollout status deployment/checkout
kubectl rollout resume deployment/checkout
```

Các lệnh trên điều khiển rollout của Deployment; chúng không tự đặt tỷ lệ traffic Canary. Nếu dùng Argo Rollouts hoặc công cụ khác, thao tác pause, promote và abort theo CLI/API của công cụ đó. Khi hủy, có thể cần đổi route trước, sau đó mới rollback hoặc scale workload theo runbook để tránh request mới đi vào phiên bản lỗi.

### 6.3. Progressive delivery trên cloud

Với cloud load balancer hoặc nền tảng phát hành có traffic shifting, bốn quyết định cũng có ý nghĩa tương tự:

- Giữ nguyên: giữ trọng số target group hoặc backend hiện tại.
- Tiếp tục: tăng trọng số của target group phiên bản mới.
- Tạm dừng: dừng automation hoặc pipeline, giữ nguyên cấu hình an toàn và điều tra.
- Hủy: chuyển trọng số về target group stable, dừng phát hành và khôi phục phiên bản trước.

Cần xác minh health check, connection draining, thời gian hội tụ route và quyền thay đổi target group. Không kết luận đã rollback chỉ vì pipeline báo thất bại; phải kiểm tra backend nào đang nhận traffic thực tế.

## 7. Ví dụ thực hành: Canary cho dịch vụ checkout

Giả sử dịch vụ checkout đang chạy phiên bản `v1`. Nhóm triển khai `v2` với kế hoạch tăng traffic theo các mốc 5%, 10%, 25%, 50% và 100%. Trước phát hành, nhóm thống nhất guardrail minh họa:

| Chỉ số | Điều kiện tiếp tục | Điều kiện hard stop |
|---|---|---|
| Error rate | Chênh lệch canary so với stable không quá 0,10 điểm phần trăm | Error rate canary vượt 1% trong cửa sổ 5 phút hoặc có lỗi giao dịch nghiêm trọng |
| p95 latency | Không cao hơn stable quá 15% | Cao hơn stable 50% liên tục trong 5 phút |
| Thanh toán thành công | Không giảm đáng kể so với stable | Phát hiện giao dịch sai hoặc tỷ lệ thành công giảm vượt ngưỡng nghiệp vụ |
| Dữ liệu | Không có lỗi schema hoặc sai lệch | Có bằng chứng ghi sai hoặc mất dữ liệu |
| Cỡ mẫu | Ít nhất 5.000 request canary và đủ 10 phút quan sát | Hard stop không cần chờ đủ mẫu |

Các ngưỡng trên chỉ là ví dụ cho bài thực hành. Dịch vụ thực tế cần đặt ngưỡng theo SLO, baseline, loại giao dịch và mức thiệt hại có thể chấp nhận.

**Checkpoint 1 — 5% traffic:** canary có error rate 0,12%, stable 0,10%, chênh lệch 0,02 điểm phần trăm; p95 cao hơn stable 8%. Nhưng canary mới nhận 1.200 request sau 10 phút, chưa đủ 5.000 request. Quyết định: **Giữ nguyên** 5%, tiếp tục thu thập mẫu.

**Checkpoint 2 — vẫn 5%:** canary đã nhận 5.800 request trong 18 phút; error rate và latency vẫn trong ngưỡng, thanh toán thành công tương đương stable, không có lỗi dữ liệu. Quyết định: **Tiếp tục** và tăng lên 10%.

**Checkpoint 3 — 10%:** dashboard metrics ngừng cập nhật do collector gặp lỗi, trong khi chưa có dấu hiệu ứng dụng lỗi. Không thể xác nhận guardrail. Quyết định: **Tạm dừng** controller; giữ traffic 10% chỉ khi người trực xác nhận các chỉ số thay thế và mức rủi ro chấp nhận được. Nếu không thể quan sát an toàn, giảm traffic về stable trong khi khôi phục telemetry.

**Checkpoint 4 — sau khi telemetry phục hồi:** nếu metric xác nhận canary tiếp tục trong ngưỡng và mẫu đủ, nhóm có thể resume rồi quyết định tiếp tục. Nhưng nếu phát hiện `v2` ghi sai trạng thái thanh toán, quyết định phải là **Hủy**: đưa traffic về `v1`, dừng rollout, xác minh giao dịch bị ảnh hưởng và thực hiện quy trình phục hồi dữ liệu.

```mermaid
flowchart TD
    A[Checkpoint 5%] --> B{Đủ mẫu và guardrail đạt?}
    B -- Thiếu mẫu, chưa có lỗi --> C[Giữ nguyên 5%]
    C --> A
    B -- Đạt --> D[Tiếp tục lên 10%]
    B -- Telemetry hoặc dependency không rõ --> E[Tạm dừng rollout]
    E --> F{Có thể quan sát an toàn?}
    F -- Có --> G[Giữ traffic hiện tại, điều tra]
    G --> A
    F -- Không --> H[Giảm traffic về stable]
    B -- Hard stop --> I[Hủy và rollback]
```

## 8. Ghi nhận quyết định và điều kiện resume

Mỗi lần Hold, Continue, Pause hoặc Abort cần được ghi lại. Một bản ghi ngắn nên có:

- Thời điểm, môi trường, dịch vụ, phiên bản và tỷ lệ traffic hiện tại.
- Cửa sổ đo, cỡ mẫu và nguồn metric được dùng.
- Giá trị quan sát của canary và stable, các guardrail đạt hoặc vi phạm.
- Quyết định, lý do, người đề xuất, người phê duyệt và người thực hiện.
- Hành động đã thực hiện ở rollout controller và traffic router.
- Điều kiện để tiếp tục, resume hoặc đóng lần phát hành.

Sau Pause, không tự động resume chỉ vì hết thời gian. Cần xác nhận nguyên nhân đã được xử lý, telemetry đáng tin cậy trở lại, traffic hiện tại an toàn, người chịu trách nhiệm có mặt và các guardrail có thể đánh giá lại. Nếu không thể khôi phục điều kiện an toàn trong thời hạn đã định, cân nhắc Abort thay vì giữ một rollout treo vô thời hạn.

Sau Abort, xác nhận traffic đã rời phiên bản mới, stable nhận tải bình thường, metric phục hồi và dữ liệu đã được kiểm tra. Giữ log, trace và artifact cần thiết để điều tra nguyên nhân gốc trước khi xóa môi trường canary.

## 9. Checklist quyết định tại mỗi checkpoint

- [ ] Đã xác định tỷ lệ traffic thực tế và phiên bản đang nhận request.
- [ ] Cửa sổ quan sát và cỡ mẫu đã đủ theo kế hoạch.
- [ ] Error rate, latency, tài nguyên và dependency nằm trong guardrail.
- [ ] Chỉ số nghiệp vụ và tính toàn vẹn dữ liệu không có dấu hiệu bất thường.
- [ ] Đã so sánh canary với stable trong cùng thời gian và cùng định nghĩa metric.
- [ ] Không có hard stop hoặc cảnh báo nghiêm trọng chưa được xử lý.
- [ ] Có đủ capacity để tăng lên bước traffic tiếp theo.
- [ ] Người có quyền quyết định và người thực thi đang sẵn sàng.
- [ ] Hành động của rollout controller và traffic router đã được xác định riêng.
- [ ] Nếu Pause hoặc Abort, có runbook và điều kiện xác nhận trạng thái ổn định sau hành động.

Phát hành tăng dần an toàn khi mỗi checkpoint đều có điều kiện rõ ràng và người chịu trách nhiệm. Giữ nguyên giúp thu thập thêm bằng chứng, tiếp tục mở rộng khi guardrail đạt, tạm dừng để xử lý điều chưa rõ và hủy khi bản phát hành gây rủi ro không thể chấp nhận. Quyết định phải dựa trên dữ liệu quan sát được và hành động thực tế của cả rollout controller lẫn traffic router.
