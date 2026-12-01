# Kiểm tra cả nhánh bật và tắt trong thời gian chuyển tiếp

## 1. Vì sao phải kiểm tra cả hai nhánh?

Feature flag cho phép triển khai code trước rồi bật hành vi mới ở một thời điểm hoặc phạm vi được kiểm soát. Cách làm này giảm rủi ro phát hành, nhưng tạo ra nhiều trạng thái mà ứng dụng phải xử lý đúng:

- Code mới đã deploy nhưng flag đang tắt.
- Code mới đã deploy và flag bật cho một nhóm người dùng.
- Các Pod phiên bản cũ và mới cùng tồn tại trong Rolling Update hoặc Canary.
- Flag đổi từ OFF sang ON hoặc từ ON về OFF khi người dùng vẫn đang gửi request.
- Dịch vụ flag chậm, mất kết nối hoặc trả về trạng thái cũ do cache.
- Hệ thống rollback về phiên bản cũ trong khi dữ liệu đã được tạo bởi nhánh mới.

Kiểm tra riêng nhánh ON chưa đủ. Nhánh OFF thường là đường fallback khi rollout chưa hoàn tất, khi kill switch được kích hoạt hoặc khi feature flag service gặp sự cố. Nếu nhánh OFF lỗi, đội vận hành có thể không tắt được tính năng mới an toàn. Ngược lại, nếu nhánh ON chưa được kiểm chứng, bật flag có thể làm lộ lỗi nghiệp vụ, dữ liệu hoặc side effect.

Mục tiêu của bài này là xây dựng cách kiểm tra cả hai trạng thái trong toàn bộ vòng đời chuyển tiếp: trước deploy, trong lúc các phiên bản cùng tồn tại, khi bật tính năng, khi tắt khẩn cấp và khi rollback.

## 2. Phân biệt phiên bản ứng dụng và trạng thái flag

Phiên bản ứng dụng và trạng thái flag là hai chiều độc lập:

- **Application version** xác định code nào đang chạy, ví dụ v1 hoặc v2.
- **Flag state** quyết định code path nào được thực thi, ví dụ OFF hoặc ON.
- **Traffic cohort** xác định request/user/tenant nào được áp dụng trạng thái hoặc phiên bản đó.

Một ứng dụng v2 có thể chạy cả nhánh cũ và nhánh mới. Một cụm production có thể đồng thời có Pod v1, Pod v2 với flag OFF và Pod v2 nhận flag ON cho một cohort. Vì vậy, không nên chỉ ghi nhận trạng thái release là “v2 đã deploy”; cần biết chính xác phiên bản, config revision, flag state và cohort.

| Phiên bản | Flag | Hành vi kỳ vọng | Mục tiêu kiểm tra |
| --- | --- | --- | --- |
| v1 | Không có flag hoặc không hỗ trợ flag | Hành vi hiện tại | Baseline và khả năng tiếp tục phục vụ |
| v2 | OFF | Hành vi tương thích cũ hoặc fallback đã thiết kế | Đảm bảo deploy code mới không tự bật tính năng |
| v2 | ON | Hành vi mới | Kiểm tra chức năng, dữ liệu và side effect mới |
| v1 + v2 cùng tồn tại | OFF | v1 giữ hành vi cũ; v2 dùng fallback cũ | Kiểm tra mixed-version rollout |
| v1 + v2 cùng tồn tại | ON cho cohort | Chỉ code có hỗ trợ flag thực hiện hành vi mới; phiên bản cũ vẫn an toàn | Kiểm tra ranh giới cohort và tương thích |
| v1 sau rollback | Flag OFF hoặc không được đánh giá | v1 tiếp tục đọc/ghi dữ liệu hiện tại | Xác minh dữ liệu do v2 tạo không làm v1 lỗi |

**Nguyên tắc:** phải kiểm tra tổ hợp phiên bản × trạng thái flag × nhóm traffic, không chỉ kiểm tra từng biến riêng lẻ.

## 3. Vòng đời flag trong một lần triển khai

Một lần phát hành có thể trải qua các trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> V1Stable: v1 đang phục vụ
    V1Stable --> V2DeployedOff: Deploy v2, flag OFF
    V2DeployedOff --> InternalOn: Bật ON cho nhóm nội bộ
    InternalOn --> CanaryOn: Bật ON cho cohort nhỏ
    CanaryOn --> ExpandedOn: Tăng phạm vi ON
    ExpandedOn --> FullyEnabled: Bật ON toàn bộ
    V2DeployedOff --> Disabled: Giữ OFF hoặc tắt lại
    InternalOn --> Disabled: Kill switch
    CanaryOn --> Disabled: Rollback flag
    ExpandedOn --> Disabled: Rollback flag
    Disabled --> V2DeployedOff: Xác minh fallback
    FullyEnabled --> Cleanup: Kết thúc cửa sổ chuyển tiếp
    Cleanup --> [*]
~~~

Các bước có thể được gộp hoặc bỏ tùy mức rủi ro. Với thay đổi ảnh hưởng thanh toán, schema hoặc luồng ghi dữ liệu, nên giữ từng cổng kiểm tra riêng để có bằng chứng trước khi mở rộng.

### 3.1. Deploy trước, flag OFF

Khi deploy v2 với flag OFF:

- Pod mới phải khởi động và Ready.
- Request vẫn chạy hành vi cũ đã được giữ trong v2.
- Không được tự phát sinh side effect mới chỉ vì code mới đã được nạp.
- Config, secret và dependency mới có thể được khởi tạo; cần kiểm tra việc khởi tạo đó không làm thay đổi dữ liệu hoặc tải production ngoài dự kiến.
- Metrics phải cho biết v2 đang chạy với flag OFF.

Đây là trạng thái quan trọng để xác minh rằng việc triển khai artifact không đồng nghĩa với việc kích hoạt tính năng.

### 3.2. Bật ON cho nhóm nội bộ

Chỉ bật cho tenant hoặc tài khoản kiểm thử đã được xác thực. Kiểm tra:

- Đúng nhóm được bật, người dùng ngoài nhóm vẫn ở OFF.
- Flag được đánh giá ở server-side theo identity đáng tin cậy.
- Hành vi mới hoạt động đúng với dữ liệu và quyền của nhóm nội bộ.
- Có thể tắt lại và xác nhận request mới quay về nhánh OFF.
- Log/metrics phân biệt được phiên bản, flag state và cohort.

Không dùng một header tùy ý do client tự gửi làm bằng chứng người dùng thuộc nhóm nội bộ. Quy tắc allowlist cần được kiểm tra ở phía server và có audit.

### 3.3. Bật ON theo cohort hoặc Canary

Khi mở cho một phần user/tenant:

- Cohort cần ổn định trong suốt hành trình người dùng.
- Chỉ phiên bản có hỗ trợ flag mới được bật nhánh mới.
- Phiên bản cũ phải tiếp tục hoạt động với trạng thái hiện tại.
- Traffic routing và flag targeting cần được quan sát riêng.
- Có điều kiện dừng nếu error rate, latency hoặc business KPI vượt guardrail.

Không giả định 5% user tương đương 5% request hoặc 5% tải. Một tenant lớn có thể tạo phần lớn request dù chỉ chiếm một phần nhỏ số tài khoản.

## 4. Ma trận kiểm thử theo phiên bản, flag và traffic

Trước khi bắt đầu, lập ma trận và đánh dấu bằng chứng cho từng tổ hợp quan trọng:

| Test case | Phiên bản | Flag state | Cohort | Kết quả cần chứng minh |
| --- | --- | --- | --- | --- |
| T01 – Baseline | v1 | Không hỗ trợ | Tất cả | Hành vi hiện tại vẫn đúng |
| T02 – Deploy an toàn | v2 | OFF | Tất cả | Pod Ready, response theo hành vi cũ |
| T03 – Nhánh ON | v2 | ON | Internal QA | Hành vi mới đúng và side effect hợp lệ |
| T04 – Nhánh OFF | v2 | OFF | Internal QA | Fallback đúng, không chạy logic mới |
| T05 – Mixed version | v1 + v2 | OFF | Tất cả | Hai phiên bản cùng phục vụ mà không lỗi |
| T06 – Mixed version + cohort | v1 + v2 | ON cho cohort | Internal/canary | Chỉ request đủ điều kiện nhận hành vi mới |
| T07 – Toggle ON → OFF | v2 | ON rồi OFF | Cùng cohort | Request mới quay về fallback, không để trạng thái lửng |
| T08 – Flag provider unavailable | v2 | Không đọc được flag | Tất cả | Hành vi fail-safe đúng thiết kế |
| T09 – Rollback code | v1 sau khi v2 chạy | OFF/không hỗ trợ | Tất cả | v1 đọc được dữ liệu hiện tại |
| T10 – Cache chưa đồng bộ | v1 + v2 | Giá trị cũ/mới khác nhau tạm thời | Nhiều Pod | Không có hành vi nguy hiểm khi propagation chậm |

Không nhất thiết mọi tổ hợp có thể có đều phải chạy full end-to-end ở mọi lần phát hành. Tuy nhiên, các đường ảnh hưởng dữ liệu, thanh toán, phân quyền và rollback phải có kiểm thử đầy đủ. Với các tổ hợp còn lại, có thể dùng pairwise/risk-based testing để giảm số trường hợp nhưng vẫn bao phủ các tương tác quan trọng.

## 5. Kiểm tra nhánh OFF

### 5.1. OFF phải thực sự giữ hành vi cũ

Khi flag OFF, xác minh:

- Response và API contract tương thích với hành vi trước khi bật tính năng.
- Không gọi service hoặc endpoint chỉ dành cho nhánh mới nếu không cần thiết.
- Không ghi field/trạng thái mới khiến phiên bản cũ không hiểu.
- Không phát message/event mới ngoài ý muốn.
- Không tạo job, email, payment hoặc webhook mới.
- Không thay đổi quyền, validation hoặc quy tắc nghiệp vụ cũ.

Ví dụ dịch vụ orders v2 bổ sung phương thức giao hàng mới. Khi flag OFF, request tạo đơn vẫn dùng cách tính phí giao hàng cũ, lưu trạng thái tương thích và không gọi nhà cung cấp giao hàng mới.

### 5.2. OFF là fallback và kill switch

OFF có thể được dùng khi:

- Candidate vừa deploy nhưng chưa qua kiểm tra.
- Một cohort gặp lỗi và cần ngừng hành vi mới.
- Flag provider không truy cập được.
- Đội vận hành cần giảm blast radius trong incident.
- Rollback ứng dụng đang được thực hiện.

Kiểm tra thời gian từ lúc tắt flag tới lúc tất cả Pod ngừng thực hiện nhánh ON. Nếu SDK cache flag trong 60 giây, một số request có thể tiếp tục dùng trạng thái cũ trong khoảng đó. Cần biết rõ propagation delay và có biện pháp cho thao tác nhạy cảm.

### 5.3. OFF không được phá dữ liệu đã tạo bởi ON

Tắt flag chỉ ngăn hành vi mới trong các lần đánh giá tiếp theo. Nó không tự xóa hoặc chuyển đổi dữ liệu đã ghi. Nhánh OFF phải xử lý an toàn dữ liệu do nhánh ON tạo ra, hoặc hệ thống phải có kế hoạch tương thích/roll forward riêng.

## 6. Kiểm tra nhánh ON

### 6.1. Kiểm tra chức năng và quy tắc nghiệp vụ

Với flag ON, xác minh:

- Nhánh code mới được thực thi đúng cho cohort được bật.
- Validation, authorization và business rules hoạt động như thiết kế.
- Response có schema và semantics đúng.
- Các dependency mới được gọi đúng endpoint, timeout và credential.
- Tác vụ ghi dữ liệu được commit đúng và có idempotency.
- Log, metrics, trace và audit ghi nhận đúng flag state/release ID.

Kiểm tra cả input hợp lệ, input biên, dữ liệu cũ và dữ liệu được tạo bởi nhánh mới. Đừng chỉ test một happy path.

### 6.2. Kiểm tra side effect

Nhánh ON có thể kích hoạt:

- Ghi database hoặc thay đổi trạng thái đơn.
- Phát event vào queue/topic.
- Gọi payment, gửi email/SMS hoặc webhook.
- Tạo file, object hoặc cache key mới.
- Chạy background worker hoặc scheduled job.

Trong test production, cần dùng transaction/sandbox/synthetic tenant phù hợp. Với thao tác thật không thể đảo, giới hạn cohort và chuẩn bị đối soát trước khi bật. Kiểm tra idempotency để retry không tạo giao dịch trùng.

### 6.3. ON phải có đường quay về OFF

Thử bật ON rồi tắt OFF trong cùng một môi trường và cùng cohort. Xác minh:

- Request mới nhận trạng thái OFF sau thời gian propagation đã công bố.
- Request đang chạy được xử lý theo semantics nhất quán.
- Session không bị trộn logic giữa các bước theo cách gây sai dữ liệu.
- Worker/job mới được pause hoặc chuyển về hành vi cũ.
- Dữ liệu được tạo trong thời gian ON vẫn đọc được.
- Dashboard hiển thị rõ thời điểm flag đổi trạng thái.

## 7. Kiểm tra khi phiên bản cũ và mới cùng tồn tại

### 7.1. Rolling Update

Trong Rolling Update, Pod v1 và v2 có thể cùng nhận request. Kiểm tra:

- v1 không cần hiểu flag mới để tiếp tục phục vụ.
- v2 với flag OFF giữ tương thích với v1.
- Nếu bật flag cho một cohort, router hoặc flag SDK chỉ đưa request phù hợp tới nhánh mới.
- Schema/API/event tương thích trong thời gian hai phiên bản cùng tồn tại.
- Readiness và graceful shutdown không làm mất request khi Pod được thay.

Không chỉ kiểm thử từng Deployment riêng. Cần test Service/gateway thực tế khi EndpointSlice chứa cả Pod v1 và v2.

### 7.2. Blue-Green

Với Blue-Green:

1. Dựng Green với flag OFF.
2. Xác minh health, config, dependency và smoke test.
3. Bật ON cho nhóm nội bộ trên Green nếu cần.
4. Chuyển traffic theo kế hoạch.
5. Giữ Blue sẵn sàng cho rollback.
6. Nếu rollback, tắt hành vi mới hoặc xác minh Blue tương thích với dữ liệu Green đã ghi trước khi chuyển route.

Không giả định route quay về Blue sẽ khôi phục trạng thái dữ liệu. Nếu Green ghi giá trị mới mà Blue không hiểu, rollback traffic có thể khiến lỗi tiếp tục.

### 7.3. Canary

Canary có thể kết hợp hai cơ chế phân phối:

- Router chọn phiên bản stable/canary.
- Feature flag chọn nhánh OFF/ON trong phiên bản có hỗ trợ.

Đây là hai lớp khác nhau. Ví dụ request vào Canary nhưng flag OFF vẫn chạy nhánh fallback; request vào Stable không nên tự động bật nhánh mới nếu Stable không hỗ trợ. Dashboard phải có cả track và flag state để phân tích chính xác.

### 7.4. Recreate

Recreate không duy trì Pod cũ/mới cùng lúc trong cùng Deployment, nhưng vẫn cần test:

- v2 flag OFF sau khi nhóm cũ đã dừng.
- v2 flag ON trong cohort thử nghiệm.
- Tắt flag khi có lỗi.
- Khả năng khởi động lại v1 nếu rollback.
- Tương thích dữ liệu do v2 tạo ra với v1.

Recreate loại bỏ giai đoạn Pod chồng lấn của Deployment, nhưng không loại bỏ các consumer, client hoặc hệ thống khác đang dùng cùng database/API.

## 8. Kiểm tra propagation, cache và tính nhất quán của flag

### 8.1. Các nguồn gây trạng thái flag khác nhau giữa Pod

Flag state có thể được phân phối qua:

- SDK kết nối trực tiếp tới feature flag service.
- Local cache trong process.
- Polling theo chu kỳ.
- Push/stream update.
- ConfigMap hoặc biến môi trường.
- Sidecar/agent cung cấp dynamic config.

Các cách này có thời gian cập nhật khác nhau. Trong lúc chuyển tiếp, Pod A có thể đã nhận ON còn Pod B vẫn giữ OFF. Nếu người dùng bị route qua nhiều Pod, hành vi có thể không nhất quán.

### 8.2. Đo thời gian propagation

Ghi lại:

- Thời điểm operator thay đổi flag.
- Thời điểm provider xác nhận giá trị mới.
- Thời điểm từng Pod/SDK nhận giá trị mới.
- Thời điểm request đầu tiên thực thi nhánh mới hoặc quay lại nhánh OFF.

Đặt một giới hạn propagation rõ ràng. Nếu vượt quá giới hạn, giữ nguyên traffic cohort hoặc tắt flag theo runbook; không tiếp tục tăng phạm vi khi trạng thái giữa các Pod chưa đồng nhất.

### 8.3. Cache stale và provider outage

Kiểm tra các trường hợp:

- Cache vẫn giữ ON sau khi operator tắt.
- Provider không truy cập được khi Pod khởi động.
- Token/credential của SDK hết hạn.
- Polling bị trễ hoặc stream bị ngắt.
- Một Pod mới khởi động với default khác Pod cũ.

Quy định default an toàn cho từng flag. Với tính năng ghi dữ liệu hoặc thanh toán, mặc định OFF thường an toàn hơn. Một số cờ vận hành có thể cần giữ last-known-good trong thời gian ngắn; điều đó phải được đánh giá theo rủi ro. Không dùng một chính sách fail-open/fail-closed cho mọi loại flag.

### 8.4. Flag evaluation nhất quán trong một request

Nếu ứng dụng đánh giá cùng flag nhiều lần trong một request, giá trị có thể đổi giữa các lần đọc. Điều này dễ tạo hành vi nửa cũ nửa mới. Nên:

- Đánh giá flag một lần ở đầu request hoặc tạo request context.
- Dùng cùng một evaluation result cho toàn bộ luồng xử lý của request.
- Với workflow nhiều bước, lưu assignment/cohort phù hợp để giữ hành vi ổn định.
- Ghi flag key, variant và revision vào trace/log theo chính sách.

Với thao tác dài hoặc transaction nhạy cảm, xác định rõ request đang chạy khi flag chuyển OFF có được hoàn tất theo nhánh ON hay phải dừng an toàn. Không cắt ngang một transaction chỉ bằng cách đổi flag.

## 9. Ví dụ Kubernetes: cấu hình và kiểm tra hai nhánh

### 9.1. Cấu hình tĩnh qua ConfigMap

Ví dụ ConfigMap giữ flag OFF:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-flags-r17
  namespace: prod
data:
  NEW_DELIVERY_FLOW: "false"
~~~

Deployment có thể nạp giá trị này qua environment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-v2
  namespace: prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
      track: candidate
  template:
    metadata:
      labels:
        app: orders
        track: candidate
      annotations:
        flag-config-revision: orders-flags-r17
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders:v2.4.0
          envFrom:
            - configMapRef:
                name: orders-flags-r17
~~~

Ví dụ minh họa cách ghim config revision vào Pod template. Khi giá trị được nạp qua environment, sửa ConfigMap không cập nhật environment của container đang chạy; cần tạo revision mới và rollout Pod. Không sửa ConfigMap tại chỗ rồi giả định mọi Pod đã nhận giá trị mới.

### 9.2. Dynamic flag service

Với feature flag SDK, ứng dụng có thể nhận trạng thái động mà không cần restart Pod. Khi đó cần kiểm tra cache TTL, polling/stream, provider outage và thời gian propagation. Tên flag, default và rule phải được quản lý tập trung; không lưu secret hoặc giá trị nhạy cảm trong flag metadata.

### 9.3. Lệnh quan sát rollout và Pod

~~~bash
kubectl -n prod rollout status deployment/orders-v2 --timeout=5m
kubectl -n prod get deployment orders-v2
kubectl -n prod get pods -l app=orders,track=candidate -o wide
kubectl -n prod describe pods -l app=orders,track=candidate
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Kiểm tra log ứng dụng theo release ID và flag state. Không in secret, token hoặc toàn bộ dữ liệu cá nhân vào terminal. Nếu flag state không xuất hiện trong log/metric, bổ sung telemetry trước khi mở rộng.

## 10. Tự động hóa kiểm thử hai nhánh

### 10.1. Unit test cho từng nhánh

Pseudocode:

~~~text
test flag OFF:
    context.flag = false
    result = create_order(valid_request)
    assert result uses legacy_delivery_rules
    assert no_new_carrier_event_was_emitted

test flag ON:
    context.flag = true
    result = create_order(valid_request)
    assert result uses new_delivery_rules
    assert exactly_one_delivery_event_was_emitted
~~~

Unit test xác nhận logic từng nhánh, nhưng chưa kiểm tra provider, cache, router hoặc mixed-version behavior.

### 10.2. Integration test

Kiểm tra:

1. SDK nhận OFF và ON đúng theo rule.
2. Identity/cohort được xác thực ở server.
3. Provider outage trả về default đã định.
4. Cache propagation nằm trong giới hạn.
5. Dependency được gọi đúng nhánh và đúng số lần.
6. Side effect có idempotency và không bị lặp.

### 10.3. End-to-end transition test

Một kịch bản E2E có thể chạy:

1. Deploy v2 với flag OFF.
2. Gửi request và xác nhận fallback.
3. Bật ON cho internal tenant.
4. Gửi request cùng tenant và xác nhận nhánh mới.
5. Gửi request tenant khác và xác nhận vẫn OFF.
6. Tắt flag.
7. Đợi propagation rồi xác nhận request mới quay về fallback.
8. Kiểm tra request đang chạy, session, queue và dữ liệu.
9. Trong môi trường lab, rollback về v1 và xác minh dữ liệu vẫn tương thích.

### 10.4. Kiểm tra tổ hợp có kiểm soát

Số lượng test có thể tăng nhanh khi có nhiều flag. Ví dụ 5 flag boolean tạo 32 tổ hợp, chưa tính phiên bản và cohort. Cách ưu tiên:

- Kiểm thử đầy đủ các flag ảnh hưởng dữ liệu, thanh toán, authorization và rollback.
- Dùng pairwise testing cho tổ hợp ít rủi ro hơn.
- Kiểm tra các flag phụ thuộc lẫn nhau và thứ tự bật/tắt.
- Xóa flag đã hết vòng đời để giảm nhánh logic và test debt.
- Không bật nhiều flag mới cùng lúc nếu chưa thể quy kết nguyên nhân khi có lỗi.

## 11. Dữ liệu, migration và rollback

### 11.1. Nhánh ON có thể tạo dữ liệu mà nhánh OFF không hiểu

Ví dụ v2 ON tạo trạng thái DELIVERY_SCHEDULED, trong khi v1 chỉ hiểu NEW, PAID và SHIPPED. Khi tắt flag, code v2 có thể quay về logic cũ nhưng dữ liệu mới vẫn còn. Nếu rollback image về v1, v1 có thể lỗi khi đọc bản ghi.

Vì vậy, kiểm thử OFF sau ON phải bao gồm dữ liệu đã tạo khi ON, không chỉ gửi một request mới trên database sạch.

### 11.2. Expand–Migrate–Contract

Để giữ khả năng chuyển tiếp:

1. **Expand:** thêm cột/bảng/field mới theo cách phiên bản cũ vẫn chạy.
2. **Migrate:** backfill hoặc chuyển đổi dữ liệu có kiểm soát, kiểm tra invariant và có thể chạy lại.
3. **Switch:** bật flag hoặc chuyển traffic khi cả hai nhánh đã tương thích.
4. **Observe:** giữ khả năng quay về nhánh OFF/phiên bản cũ trong cửa sổ rollback.
5. **Contract:** chỉ xóa cấu trúc cũ sau khi không còn code, worker, client hoặc đường rollback cần đến.

Không chạy destructive migration chỉ vì flag đang OFF. Migration và feature enablement là hai quyết định khác nhau.

### 11.3. Phân biệt tắt flag, rollback code và phục hồi dữ liệu

| Hành động | Thay đổi gì? | Không tự làm gì? |
| --- | --- | --- |
| Tắt flag | Chọn nhánh fallback cho lần đánh giá tiếp theo | Không xóa dữ liệu đã ghi, không đảo payment/event |
| Rollback ứng dụng | Chạy lại image/Pod template trước | Không tự hoàn tác schema, queue hoặc side effect |
| Rollback config | Khôi phục config/flag revision | Không bảo đảm mọi Pod nhận ngay; không sửa dữ liệu |
| Restore database | Khôi phục database theo backup/PITR | Có thể mất dữ liệu mới; không đảo side effect ở hệ thống ngoài |
| Roll forward | Phát hành bản sửa tương thích với trạng thái dữ liệu hiện tại | Cần kiểm thử và quản lý migration mới |

### 11.4. Điều kiện rollback

Trước khi phát hành, xác định:

- Flag OFF có thể được áp dụng và propagation trong bao lâu?
- Phiên bản cũ có hiểu schema và dữ liệu do ON tạo ra không?
- Stable còn capacity để nhận traffic không?
- Image/config/secret cũ còn tồn tại và có quyền sử dụng không?
- Worker, queue và scheduled job có thể pause/resume an toàn không?
- Nếu dữ liệu không tương thích, ai quyết định roll forward hoặc restore?

## 12. Quan sát và tiêu chí PASS/FAIL

### 12.1. Telemetry phải phân biệt phiên bản và flag state

Gắn các thuộc tính:

- service, environment, release ID và image digest.
- app version và config revision.
- flag key, evaluated state và variant.
- track/cohort/tenant group ở mức phù hợp.
- route, status, latency và kết quả nghiệp vụ.

Không dùng user ID, email, order ID hoặc request ID làm metric label có cardinality cao. Định danh chi tiết nên nằm trong log/trace có kiểm soát quyền và retention.

### 12.2. Chỉ báo cần so sánh giữa ON và OFF

| Nhóm | Nhánh OFF | Nhánh ON |
| --- | --- | --- |
| Chức năng | Hành vi cũ/fallback đúng | Hành vi mới đúng |
| Reliability | Error/timeout không tăng do code mới | Không có regression vượt guardrail |
| Latency | Không gọi dependency mới ngoài ý muốn | Latency và tail latency nằm trong SLO |
| Tài nguyên | Không có background work thừa | CPU/memory/connection phù hợp |
| Dữ liệu | Không ghi field/state mới ngoài ý muốn | Ghi đúng schema và invariant |
| Side effect | Không phát event/email/payment mới | Đúng số lần, idempotent và có thể đối soát |
| Cohort | Người không đủ điều kiện vẫn OFF | Chỉ cohort được phép mới ON |
| Rollback | Fallback ổn định sau khi tắt | Dữ liệu ON vẫn tương thích khi quay về OFF |

### 12.3. Ma trận quyết định

| Kết quả | Điều kiện | Hành động |
| --- | --- | --- |
| PASS | Cả ON/OFF đúng, mixed-version ổn định, propagation đạt, dữ liệu tương thích | Có thể tiếp tục rollout theo kế hoạch |
| HOLD | Thiếu telemetry, sample chưa đủ, propagation chưa đồng nhất | Giữ cohort/traffic hiện tại và thu thập thêm |
| FAIL | Một nhánh sai, lỗi dữ liệu, side effect lặp, lỗi authorization | Tắt flag hoặc dừng rollout; điều tra trước khi mở lại |
| ROLLBACK | Lỗi nghiêm trọng hoặc không thể bảo đảm hành vi an toàn | Đưa flag về OFF, chuyển traffic về Stable và xử lý dữ liệu theo runbook |

Không xem “không có metric” là PASS. Nếu không xác định được flag state thực tế của request, chưa đủ bằng chứng để mở rộng.

## 13. Lỗi thường gặp khi chỉ kiểm tra một nhánh

| Triệu chứng | Nguyên nhân | Cách phòng ngừa |
| --- | --- | --- |
| Deploy thành công nhưng tính năng tự bật | Default flag sai hoặc config thiếu | Đặt default an toàn và test v2 OFF trước |
| Tắt flag nhưng một số Pod vẫn chạy ON | Cache/propagation chậm hoặc Pod dùng config cũ | Đo propagation, ghi config revision và xác minh từng Pod |
| ON hoạt động nhưng OFF trả lỗi | Nhánh fallback không được test hoặc dữ liệu đã đổi | Test OFF sau ON trên dữ liệu đã phát sinh |
| v1 lỗi khi rollback | v2 ghi schema/value mà v1 không hiểu | Expand–Migrate–Contract và test rollback |
| Một số user thấy hai hành vi | Cohort không ổn định hoặc flag được đánh giá nhiều lần | Sticky assignment và request context |
| Flag provider outage làm request lỗi | Không có default/cache policy | Xác định fail-safe theo loại flag và test outage |
| Payment/event bị phát hai lần | Retry hoặc hai nhánh cùng tạo side effect | Idempotency, dedupe và kiểm tra event count |
| Flag OFF nhưng worker vẫn chạy logic mới | Worker không dùng cùng flag hoặc scheduler không pause | Kiểm tra toàn bộ producer/consumer/job |
| Dashboard không biết nhánh nào gây lỗi | Thiếu flag state/version labels | Bổ sung telemetry trước rollout |

## 14. Bài thực hành: kiểm thử hai nhánh của orders

**Bối cảnh:** dịch vụ orders v1 đang phục vụ production. v2 bổ sung phương thức giao hàng mới qua flag NEW_DELIVERY_FLOW. Nhóm muốn deploy v2 trước, bật cho nhân viên nội bộ, sau đó Canary cho một phần tenant và vẫn giữ đường rollback.

### Phần A – Chuẩn bị

1. Ghi image digest, config revision, schema revision và flag owner.
2. Xác định default OFF, internal allowlist và cohort Canary.
3. Kiểm tra migration có tương thích v1 hay không.
4. Xác định side effect: ghi đơn, phát event, gọi carrier, gửi thông báo.
5. Chốt error/latency/business guardrail và propagation limit.

### Phần B – Kiểm tra OFF

1. Deploy v2 với flag OFF.
2. Gửi request tạo đơn mẫu.
3. Xác nhận logic giao hàng cũ, response và dữ liệu đúng.
4. Xác nhận không gọi carrier API mới và không phát event mới ngoài dự kiến.
5. So sánh metrics với baseline v1.

### Phần C – Kiểm tra ON

1. Bật flag cho internal tenant.
2. Gửi cùng request mẫu với flag ON.
3. Xác nhận logic mới, schema, event và response.
4. Kiểm tra idempotency bằng request retry có kiểm soát.
5. Tắt flag và xác nhận request mới trở về nhánh OFF.

### Phần D – Kiểm tra chuyển tiếp

1. Trong lab, chạy v1 và v2 cùng lúc.
2. Gửi request qua Service/gateway để xác nhận v1 và v2 cùng phục vụ.
3. Bật flag cho một cohort chỉ trên phiên bản hỗ trợ.
4. Mô phỏng flag provider outage và cache stale.
5. Rollback về v1, kiểm tra dữ liệu do v2 ON tạo ra.
6. Ghi thời gian propagation, số lỗi, side effect và kết quả dữ liệu.

**Tiêu chí hoàn thành:** người học chứng minh được nhánh OFF và ON đều đúng; phân biệt được version, flag state và cohort; kiểm tra được mixed-version transition, propagation và provider outage; và xác nhận dữ liệu vẫn an toàn khi tắt flag hoặc rollback.

## 15. Checklist trước khi bật flag hoặc mở rộng rollout

### Phiên bản và cấu hình

- [ ] Image digest, release ID và config revision đã được ghi nhận.
- [ ] Default flag OFF đã được xác minh.
- [ ] Phiên bản cũ không phụ thuộc flag mới để tiếp tục phục vụ.
- [ ] Config/secret và flag provider có chính sách outage/cache rõ ràng.

### Nhánh OFF và ON

- [ ] Nhánh OFF giữ hành vi fallback và API contract đúng.
- [ ] Nhánh ON hoàn thành chức năng và business rules đúng.
- [ ] Side effect được kiểm soát, idempotent và có thể đối soát.
- [ ] Cohort/allowlist được xác thực ở server và ổn định.
- [ ] Đã thử ON → OFF và đo propagation thực tế.

### Chuyển tiếp và dữ liệu

- [ ] Đã test tổ hợp version × flag × cohort quan trọng.
- [ ] Rolling/Canary mixed-version không gây lỗi.
- [ ] Blue-Green có thể chuyển route và quay lại khi dữ liệu tương thích.
- [ ] Schema/data dùng Expand–Migrate–Contract khi cần.
- [ ] Worker, queue, scheduler và consumer có cùng quy tắc bật/tắt.

### Quan sát và khôi phục

- [ ] Metrics/log/trace phân biệt version, flag state và release ID.
- [ ] Có guardrail cho error, latency, resource và business KPI.
- [ ] Có điều kiện HOLD/FAIL/ROLLBACK và người chịu trách nhiệm.
- [ ] Stable/image/config cũ còn sẵn sàng và đủ capacity.
- [ ] Đã kiểm thử rollback trên dữ liệu phát sinh từ nhánh ON.

**Ghi nhớ:** một feature flag chỉ an toàn khi cả hai nhánh đều được kiểm chứng trong trạng thái chuyển tiếp thực tế. Nhánh OFF phải là fallback đáng tin cậy; nhánh ON phải đúng chức năng và side effect; các phiên bản cũ/mới phải tương thích với dữ liệu; và thay đổi flag phải lan tới các Pod trong thời gian đã xác định. Kiểm tra đủ các điều kiện đó trước khi mở rộng cohort hoặc kết thúc cửa sổ rollback.
