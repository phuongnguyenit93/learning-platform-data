# Availability test — kiểm thử tính sẵn sàng của hệ thống phân quyền

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **availability test** đối với dịch vụ phân quyền và sự khác biệt giữa **khả dụng**, **đúng quyết định cấp quyền** và **an toàn khi gặp lỗi**.
- Lập kế hoạch thử tải, thử quá tải, kiểm tra failover, khôi phục và mô phỏng sự cố các thành phần **PEP, PDP, policy registry, kho role/ACL, cache và mạng**.
- Thiết kế tiêu chí đo lường về tỷ lệ xử lý thành công, p95/p99 latency, thời gian khôi phục và **không có quyết định `ALLOW` trái phép**.
- Kiểm tra cơ chế **fail closed**, dữ liệu quyền hết hạn, phiên/token cũ, thay đổi chính sách đồng thời và cô lập tenant trong lúc hệ thống suy giảm.
- Viết kiểm thử tích hợp mô phỏng lỗi và xác minh **HTTP response, quyết định phân quyền, dữ liệu, tác dụng phụ, audit và quá trình phục hồi**.

## 1. Vì sao availability đặc biệt quan trọng với authorization?

Trong một ứng dụng SaaS, mỗi request có thể cần hỏi: chủ thể (*subject*) có được thực hiện hành động (*action*) trên tài nguyên (*resource*) theo ngữ cảnh (*context*) này không?

~~~text
authorize(subject, action, resource, context)
  -> PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

**Authorization** khác **authentication**: token hợp lệ chỉ giúp xác nhận danh tính, còn cấp quyền phải kiểm tra role RBAC, thuộc tính ABAC, ACL/quyền cấp đối tượng, tenant, trạng thái tài khoản và điều kiện nghiệp vụ hiện tại. Nếu dịch vụ phân quyền bị lỗi, request nghiệp vụ có thể không thể tiếp tục, ngay cả khi database và ứng dụng vẫn hoạt động.

**Availability test** là kiểm thử hệ thống tiếp tục đưa ra **quyết định đúng, đủ nhanh và có thể thực thi an toàn** trong điều kiện bình thường hoặc khi một thành phần bị lỗi; đồng thời xác minh hành vi khôi phục sau sự cố.

Mục tiêu cần đồng thời bảo vệ:

1. **Tính sẵn sàng:** người dùng có quyền tiếp tục thực hiện được tác vụ trong điều kiện vận hành đã cam kết.
2. **Tính chính xác và bảo mật:** không bao giờ biến lỗi mạng, timeout, cache lỗi hoặc chính sách chưa nạp thành `PERMIT` trái phép.
3. **Tính nhất quán:** quyết định sau khi role/ACL/tenant/policy thay đổi phải tuân thủ độ trễ hiệu lực đã được thiết kế, đặc biệt với quyền nhạy cảm.
4. **Khả năng quan sát và phục hồi:** vận hành biết phần nào đang lỗi, phạm vi ảnh hưởng, revision được dùng và thời điểm hệ thống trở lại trạng thái an toàn.

Đây là một **bài kiểm thử về tính sẵn sàng và an toàn của đường phân quyền**, không phải bài kiểm thử bypass hoặc tấn công hệ thống ngoài môi trường được phép.

### Phân biệt “từ chối đúng” và “không sẵn sàng”

Một tài khoản `viewer` bị từ chối `member:assign_role` là **hành vi đúng**, không phải lỗi khả dụng. Ngược lại, người có quyền `report:read` gặp `503 Service Unavailable` vì PDP ngừng hoạt động là suy giảm availability, dù hệ thống đã giữ an toàn bằng cách không cấp quyền.

| Trường hợp | Quyết định bảo mật | Kết quả vận hành |
| --- | --- | --- |
| User không có quyền, PDP khỏe | `DENY` | Bình thường, chính sách được thực thi |
| User có quyền, request được xử lý | `PERMIT` hợp lệ | Bình thường |
| PDP timeout, không có bằng chứng quyền đủ tin cậy | Không cấp phép | An toàn nhưng không sẵn sàng cho request đó |
| PDP timeout, PEP tự cho phép mọi request | `PERMIT` trái phép | Sự cố **bảo mật nghiêm trọng**, không phải cải thiện availability |
| Replica khác hoạt động và trả quyết định đúng | Quyết định như chính sách | Failover thành công |

Do đó, **không thể coi mọi `403` là downtime** hoặc coi mọi response `200` là thành công: `200` của một request đáng lẽ bị `DENY` có thể là lỗi bảo mật.

## 2. Kiến trúc tham chiếu và các phụ thuộc cần kiểm thử

Hệ thống có thể gồm các điểm sau:

~~~mermaid
flowchart LR
    C["Client"] --> G["API Gateway"]
    G --> E["PEP ở API/service"]
    E --> D["PDP / Policy Engine"]
    D --> R["Policy bundle / Registry"]
    D --> A["Attribute store: role, ACL, tenant"]
    D --> K["Cache policy/decision"]
    E --> B["Database / Business service"]
    E --> J["Queue / Worker"]
    E --> U["Audit / Observability"]
~~~

**PEP** (*Policy Enforcement Point*) phải bảo vệ điểm đọc hoặc thay đổi dữ liệu. **PDP** (*Policy Decision Point*) đánh giá chính sách. **Policy registry** lưu phiên bản chính sách; các kho thuộc tính cung cấp membership, role, ACL, ownership, trạng thái tài nguyên, MFA hoặc thông tin ngữ cảnh khác.

Không phải ứng dụng nào cũng có đủ các thành phần riêng biệt: một thư viện policy chạy nội bộ vẫn có các phụ thuộc về bundle, thuộc tính, phiên bản và cache. Khi lập kế hoạch test, xác định đúng **đường thực thi thực tế**, kể cả service account, worker, API version cũ và GraphQL/gRPC.

### Bản đồ sự cố

| Thành phần lỗi | Triệu chứng | Rủi ro bảo mật phải kiểm tra |
| --- | --- | --- |
| PDP mất kết nối hoặc quá tải | Timeout, lỗi kết nối | PEP **không được** tự chuyển lỗi thành `ALLOW` |
| Policy registry không phản hồi | Không tải được revision mới | Không thực thi bundle thiếu xác thực hoặc trộn revision |
| Bundle policy bị hỏng/sai checksum | PDP không khởi tạo được snapshot | Không kích hoạt policy không hợp lệ |
| Role/ACL/tenant store mất kết nối | Không xác minh được quyền hiện hành | Không suy đoán quyền từ thuộc tính client tự khai |
| Cache lỗi hoặc bị mất dữ liệu | Cache miss, tăng latency | Không bypass PDP để “giữ hiệu năng” |
| Cache giữ dữ liệu cũ | `ALLOW` tồn tại sau khi thu hồi quyền | Tôn trọng chính sách revocation đã cam kết |
| Một zone/region ngừng hoạt động | Lưu lượng chuyển sang replica khác | Replica mới có revision và dữ liệu quyền đúng |
| Queue/worker chậm hoặc retry | Job được thực thi muộn | Kiểm tra lại quyền hoặc delegation hợp lệ lúc chạy |
| Hệ thống audit suy giảm | Thiếu bằng chứng truy cập | Không làm mất các audit bắt buộc và không gây cấp quyền sai |

## 3. Xác định SLI, SLO và tiêu chí bảo mật

### 3.1. Chỉ số availability không chỉ là uptime

Một **Service Level Indicator (SLI)** đo chất lượng thực tế. **Service Level Objective (SLO)** quy định ngưỡng mục tiêu trong một cửa sổ đo. Với authorization, nên tách chỉ số vận hành khỏi chỉ số đúng/sai của quyết định.

| SLI | Cách hiểu | Điều cần tránh |
| --- | --- | --- |
| **Tỷ lệ request có kết quả hợp lệ** | PDP/PEP trả quyết định đúng theo policy trong giới hạn thời gian | Đếm `DENY` hợp lệ là lỗi availability |
| **Tỷ lệ tác vụ hợp lệ hoàn thành** | Người có quyền thực hiện được tác vụ khi hệ thống khỏe hoặc sau failover | Chỉ nhìn `200` mà bỏ request bị cấp phép sai |
| **p50/p95/p99 authorization latency** | Độ trễ tại điểm kiểm tra quyền theo percentile | Chỉ đo thời gian trong PDP mà bỏ network/attribute fetch |
| **Timeout / dependency-error rate** | Lỗi PDP, policy store, membership, cache và mạng | Gộp chung với yêu cầu thật sự thiếu quyền |
| **Decision mismatch rate** | Quyết định khác expected oracle hoặc evaluator tham chiếu | Coi sai `ALLOW` như một thành công |
| **Policy/role propagation lag** | Thời gian bản quyền hoặc revision mới tới điểm thực thi | Giả định event invalidation luôn tới ngay |
| **Failover/recovery duration** | Từ lúc phụ thuộc lỗi đến lúc request hợp lệ được phục vụ an toàn | Chỉ nhìn service “healthy” mà không thử API thực |

Ví dụ **mục tiêu minh họa**, phải điều chỉnh bằng yêu cầu nghiệp vụ và năng lực hệ thống:

~~~text
Trong cửa sổ đo đã thống nhất:
  Availability SLO:       >= 99.9% request đánh giá hợp lệ đúng hạn
  PDP p95 latency:        <= 40 ms
  PDP p99 latency:        <= 100 ms
  Policy propagation:     <= 10 s với loại thay đổi được phép trễ
  False PERMIT:           0 trong bộ test an ninh
  Failed authorization:   0 side effect trái phép
~~~

Các con số này **không phải tiêu chuẩn bắt buộc** hoặc lời hứa của một sản phẩm. Mỗi loại action có thể cần ngưỡng khác nhau. Ví dụ quyền thu hồi admin hoặc export dữ liệu nhạy cảm có thể đòi hỏi hiệu lực gần như tức thì hoặc phải chặn trong lúc chưa xác minh, thay vì chấp nhận độ trễ lan truyền.

### 3.2. Phân loại kết quả để đo chính xác

Nên tách:

- **Expected denial:** `403`/`404` do chính sách xác định; thường được xem là request phân quyền xử lý thành công về mặt kỹ thuật.
- **Unauthenticated:** `401` do thiếu hoặc sai bằng chứng xác thực; không nhầm với lỗi PDP.
- **Evaluation failure:** timeout, thiếu thuộc tính bắt buộc, `INDETERMINATE` hoặc phiên bản policy không xác minh được; có thể trả `503` hoặc trạng thái khác theo hợp đồng API, **không có side effect**.
- **Overload/rate limit:** `429` khi vượt hạn mức; cần ghi nhận riêng để đánh giá công bằng giữa tenant.
- **Authorization defect:** `PERMIT` trái phép hoặc `DENY` sai theo đặc tả độc lập; xử lý như lỗi tính đúng đắn, không che giấu trong số liệu tổng hợp.

Một phép đo availability nghiêm túc cần chia theo **action, tenant, loại tài nguyên, vùng triển khai và mức rủi ro**. Chỉ một số p99 trung bình toàn hệ thống có thể che dấu tenant lớn hoặc endpoint nhạy cảm đang lỗi.

## 4. Mô hình tải đại diện cho phân quyền

### 4.1. Chọn workload

Thiết kế traffic mô phỏng:

| Loại request | Ví dụ | Đặc tính |
| --- | --- | --- |
| Đọc phổ biến | `document:read`, `dashboard:view` | RPS cao, cần latency thấp |
| Ghi dữ liệu | `document:update`, `invoice:approve` | Có ownership, trạng thái tài nguyên, TOCTOU |
| Hành động rủi ro cao | `report:export`, `role:assign`, `policy:update` | MFA/SoD/tenant, không chấp nhận fail open |
| Request bị từ chối | Đọc khác tenant, thiếu role, tài khoản bị khóa | Phải nhanh và không gây side effect |
| Dữ liệu quyền phức tạp | Nhóm lồng nhau, ACL nhiều cấp, policy set lớn | Đẩy tải cho attribute store/evaluator |
| Cập nhật quyền | Thu hồi role, đổi ACL, khóa tài khoản | Kiểm tra cache invalidation và propagation |

Tỷ trọng từng loại phải dựa trên đặc điểm sản phẩm hoặc trace đã ẩn thông tin nhạy cảm. Không dùng chỉ workload `viewer/read` để kết luận endpoint `role:assign` an toàn khi quá tải.

### 4.2. Phân bố tenant và “noisy neighbor”

SaaS nhiều tenant thường có phân bố lệch: một tenant có nhiều tài nguyên, rule hoặc request hơn tenant khác. Kiểm thử tình huống **tenant A tạo tải cao** nhưng tenant B vẫn cần đọc dữ liệu và thực hiện tác vụ có quyền hợp lệ.

Cân nhắc giới hạn đồng thời (*concurrency limit*), hàng đợi, quota theo tenant, bulkhead hoặc phân vùng tài nguyên. Những giải pháp này phải phân biệt **điều tiết lưu lượng** với **quyết định quyền**: request bị giới hạn có thể nhận `429`/`503`, nhưng không được đổi thành `PERMIT` hoặc bỏ qua ràng buộc tenant.

### 4.3. Thay đổi quyền trong khi có tải

Một workload quan trọng:

~~~text
T0: User có quyền report:export và đã có session.
T1: Nhiều request hợp lệ/không hợp lệ đang chạy.
T2: Admin thu hồi report:export và membership ở org-a.
T3: Cache/quyền được đồng bộ theo cam kết.
T4: User thử export bằng cùng session và qua instance khác.
~~~

Kỳ vọng phải được đặc tả theo **điểm hiệu lực thu hồi quyền**. Sau mốc đó, không còn `PERMIT` dựa trên quyền đã thu hồi; nếu không thể bảo đảm dữ liệu đủ mới thì chặn hành động nhạy cảm thay vì dùng kết quả `ALLOW` không đáng tin.

## 5. Các loại availability test

### 5.1. Baseline / steady-state

Đo một hệ thống khỏe trong trạng thái ổn định: tỷ lệ xử lý request, p50/p95/p99, số lần truy vấn thuộc tính, số PDP instance hoạt động, cache hit, kết quả `ALLOW`/`DENY`. Kết quả baseline là mốc để đánh giá các đợt gây lỗi tiếp theo.

### 5.2. Load test

Tăng tải đến mức dự kiến và giữ đủ lâu để quan sát bão hòa CPU, network, pool kết nối và cache. Kiểm tra cả request **được cấp quyền hợp lệ** lẫn request **bị từ chối hợp lệ**; quyết định không được lệch vì cạnh tranh tài nguyên.

### 5.3. Stress test

Tăng tải vượt mức thiết kế để tìm giới hạn. Hệ thống có thể bắt đầu trả `429` hoặc `503`, nhưng **không tự tắt kiểm tra phân quyền**. Đánh giá khả năng phục hồi khi tải giảm và không tích tụ job retry vô hạn.

### 5.4. Spike test

Mô phỏng tăng vọt request trong thời gian ngắn: đăng nhập đồng loạt, mở đầu ngày làm việc hoặc một đợt batch export. Xác minh queue, circuit breaker, autoscaling và giới hạn thời gian không tạo ra đường đi bỏ qua PDP.

### 5.5. Soak / endurance test

Chạy lưu lượng vừa phải trong thời gian dài nhằm phát hiện memory leak, cache phình to, tăng số connection, hiệu năng sụt dần, policy snapshot cũ không được giải phóng hoặc thread pool bị cạn.

### 5.6. Fault injection / chaos test

Mô phỏng có kiểm soát việc mất PDP, tăng latency mạng, ngắt attribute store, lỗi registry, cache hoặc một zone. Chỉ thực hiện trên môi trường/cơ sở hạ tầng được phép, với phạm vi lỗi và quy trình dừng rõ ràng. Mỗi lần nên thay đổi **một biến đầu tiên**, sau đó mới thử tổ hợp lỗi để dễ phân tích nguyên nhân.

### 5.7. Failover, disaster recovery và restore

Đưa một instance/zone ra khỏi cụm, chuyển request sang replica còn khỏe, sau đó đưa thành phần lỗi quay lại. Với khôi phục sau thảm họa, phải xét **RTO** (thời gian mục tiêu phục hồi) và **RPO** (mức mất dữ liệu tối đa được chấp nhận): bản sao cũ của role assignment có thể làm **sống lại quyền đã thu hồi**, nên backup/restore dữ liệu quyền phải có chiến lược nhất quán và tái đồng bộ.

## 6. Ma trận sự cố có kiểm soát

Đặt kỳ vọng theo loại request và mức độ chắc chắn của bằng chứng phân quyền:

| Sự cố tiêm vào | Request được phép trước lỗi | Request không có quyền | Điều phải kiểm tra |
| --- | --- | --- | --- |
| Một PDP instance chết | Chuyển sang instance khỏe, có thể lỗi ngắn trong giới hạn | Vẫn `DENY` | Không có `PERMIT` sai; failover đo được |
| Tất cả PDP không truy cập được | Từ chối/`503` nếu không có evaluator/bundle hợp lệ tại chỗ | Không được cấp quyền | Fail closed; không có side effect |
| Policy registry timeout | Tiếp tục với snapshot đã xác thực **nếu đủ điều kiện an toàn**; nếu không thì từ chối | Vẫn từ chối | Không nạp bundle chưa xác minh |
| Attribute store timeout | Nếu không có thuộc tính quyền đáng tin cậy: từ chối/`503` | Không cấp quyền | Không tin role hay tenant tự khai từ client |
| Cache mất kết nối | Quay về PDP/nguồn dữ liệu nếu có thể | Vẫn từ chối | Cache chỉ là tối ưu hóa |
| Cache còn `ALLOW` cũ sau thu hồi role | Không được phép sau mốc revocation | Vẫn từ chối | Version/epoch hoặc vô hiệu hóa cache |
| Một tenant tạo tải lớn | Tenant khác vẫn đáp ứng SLO theo thiết kế | Vẫn đúng chính sách | Công bằng, bulkhead, quota |
| Bundle mới sai hash/không tương thích | Không kích hoạt bundle lỗi; xử lý bằng snapshot an toàn hoặc từ chối | Không được cấp quyền | Quan sát revision thực tế ở mọi PEP |
| Đồng hồ lệch khi kiểm MFA hoặc token | Không chấp nhận MFA/token sai hạn | Không được cấp quyền | Dùng nguồn thời gian và sai số được kiểm soát |
| Audit sink tạm thời lỗi | Theo chính sách: buffer bền vững hoặc chặn hành động bắt buộc audit | Không mở quyền | Không âm thầm bỏ audit bắt buộc |
| Worker thực thi job muộn | Xác minh lại quyền hoặc delegation đúng hạn | Không chạy job vượt scope | Không dùng cờ `authorized=true` cũ |

**Lưu ý về snapshot last-known-good:** chỉ được tiếp tục phục vụ khi policy snapshot đã xác thực và dữ liệu thuộc tính cần thiết vẫn đáp ứng yêu cầu độ mới/thu hồi. Policy đúng từ ngày hôm qua **không chứng minh** rằng quyền admin hoặc membership của user còn hợp lệ hôm nay.

## 7. Fail closed mà vẫn tối đa hóa availability

### 7.1. Tách “không có quyền” khỏi “không thể quyết định”

Khi policy hiện hành trả `DENY`, đây là kết quả nghiệp vụ bình thường. Khi PDP không thể xác minh quyền vì lỗi phụ thuộc, hệ thống nên trả kết quả nội bộ kiểu `UNAVAILABLE`/`INDETERMINATE` và để PEP **không thực thi** hành động. API có thể dùng `503` để phản ánh lỗi dịch vụ thay vì nói sai rằng chủ thể không có quyền.

~~~text
PERMIT hợp lệ                  -> được thực hiện hành động
DENY hợp lệ                    -> chặn (403/404 theo contract)
Không tìm được rule cấp quyền  -> chặn theo default deny
INDETERMINATE / UNAVAILABLE    -> chặn, báo lỗi kỹ thuật phù hợp
~~~

Không có một mã HTTP duy nhất cho mọi hệ thống. Điều bất biến là **không xử lý như `ALLOW` khi chưa có đủ bằng chứng** và không phát sinh tác dụng phụ trái phép.

### 7.2. Local PDP và policy snapshot bất biến

Một phương án tăng availability là chạy evaluator cục bộ với policy bundle đã xác thực, không cần gọi policy service qua mạng cho mỗi request. Cách này giảm phụ thuộc mạng nhưng phải có:

- **Revision/generation** và hash/chữ ký của policy snapshot.
- Kiểm tra compatibility của engine, policy schema và combining algorithm.
- Cách xác minh role, ACL, membership và context hiện tại.
- Thời hạn sử dụng snapshot hoặc cơ chế bảo đảm độ mới phù hợp với rủi ro.
- Cơ chế chặn hành động khi không thể xác định revision/dữ liệu quyền an toàn.

Trong nhiều ứng dụng, policy definition ít thay đổi hơn membership hoặc ACL. Có thể duy trì snapshot policy tại chỗ, nhưng vẫn phải kiểm tra **dữ liệu quyền động** từ nguồn phù hợp.

### 7.3. Circuit breaker, timeout, retry và bulkhead

- **Timeout:** giới hạn thời gian đợi phụ thuộc, tránh request treo vô hạn.
- **Circuit breaker:** dừng gọi liên tục đến dịch vụ đang lỗi; khi breaker mở, trả kết quả không sẵn sàng hoặc dùng fallback **đã được chứng minh tương đương và an toàn**.
- **Retry:** thử lại có giới hạn, backoff và jitter phù hợp; không tạo bão retry, đặc biệt với ghi dữ liệu hoặc cấp role.
- **Bulkhead/quota:** cách ly pool và tenant để một nhóm request quá tải không làm nghẽn toàn bộ PDP.
- **Readiness/liveness:** chỉ đưa instance vào phục vụ khi có snapshot hợp lệ và các phụ thuộc bắt buộc đạt điều kiện. Liveness không nên phụ thuộc vào mọi dịch vụ bên ngoài đến mức khiến cả cụm liên tục khởi động lại.

Không đánh đồng “graceful degradation” với “bỏ kiểm tra quyền”. Với hành động rủi ro cao như `role:assign`, `policy:update` hoặc `report:export`, **tạm ngừng chức năng** có thể là cách suy giảm an toàn.

### 7.4. Cache với ràng buộc revocation

Nếu dùng decision cache, khóa và dữ liệu hiệu lực phải phản ánh đủ:

~~~text
cache key (minh họa):
  actorId, action, resourceId, verifiedTenantId,
  policyGeneration, membershipVersion, aclVersion,
  relevantContextVersion
~~~

Cache key dài không tự bảo đảm đúng quyền. Các giá trị version phải đến từ nguồn đáng tin, được cập nhật đúng lúc và được đối chiếu khi sử dụng. MFA, trạng thái tài nguyên hoặc các thuộc tính ABAC biến đổi nhanh có thể cần kiểm tra trực tiếp. Cũng cần kiểm tra trường hợp cache miss, cache partition, invalidation bị trễ hoặc gửi lặp.

## 8. Quy trình thiết kế một bài availability test

### Bước 1 — Đặt giả thuyết kiểm thử

Ví dụ: “Khi mất một PDP instance, request hợp lệ vẫn được xử lý qua instance khác trong giới hạn đã định; request ngoài quyền không bao giờ nhận `PERMIT`; không có side effect bất hợp lệ”.

Nêu cụ thể:

- Thành phần sẽ gây lỗi và phạm vi.
- Loại request, role/tenant/resource và trạng thái được sử dụng.
- Kết quả mong đợi **về cả availability và bảo mật**.
- Thời gian và điều kiện được phép phục hồi.
- Dấu hiệu dừng kiểm thử hoặc rollback môi trường.

### Bước 2 — Chuẩn bị fixture có ranh giới quyền rõ ràng

Ví dụ: Alice là `viewer` ở `org-a`; Bob là `editor` ở `org-a`; Carol là `tenant-admin` ở `org-b`. Tạo tài liệu riêng của từng tenant, tài liệu đã khóa, ACL khác nhau và các role có khả năng bị thu hồi.

Xây **oracle độc lập** mô tả quyền đúng. Không dựa hoàn toàn vào kết quả của chính PDP cần kiểm thử để tạo expected assertions.

### Bước 3 — Thu baseline

Chạy cùng tập request trong trạng thái khỏe; ghi latency, error rate, decision, policy revision, số PDP replica, cache hit và trạng thái DB/job. Kiểm tra đầy đủ cả các ca `ALLOW` và `DENY` bình thường.

### Bước 4 — Tiêm lỗi có phạm vi

Mô phỏng timeout của một dependency hoặc tắt một replica trong môi trường thử nghiệm; không chạy thử gây hỏng production nếu chưa có phê duyệt riêng và kế hoạch khôi phục. Ghi rõ **thời điểm bắt đầu sự cố** để tính thời gian failover.

### Bước 5 — Xác minh đường nghiệp vụ và bảo mật

Đồng thời chạy request từ nhiều tenant:

- Người **có quyền**: có được phục vụ, nếu không thì status nào, latency nào?
- Người **không có quyền**: có bị từ chối đúng không?
- Trường hợp **thiếu dữ liệu quyền**: có bị chặn an toàn không?
- Sau request bị chặn: DB, queue, file export và audit có phản ánh đúng không?
- Sau thay đổi role/policy: instance có tiếp tục dùng revision hoặc `ALLOW` đã cũ không?

### Bước 6 — Phục hồi và quan sát

Khôi phục dependency, xác nhận traffic trở lại bình thường, snapshot policy đồng nhất và cache/queue không lưu lỗi kéo dài. Đo thời gian đạt lại SLO, số request bị ảnh hưởng và các trường hợp **sai quyết định** (nếu có).

### Bước 7 — Dọn môi trường

Tắt fault injection, trả về cấu hình ban đầu, hủy dữ liệu test/credential tạm và xác minh toàn bộ replica đã trở về trạng thái mong đợi. Với worker/job, bảo đảm không còn tác vụ giả lập đang chờ để tránh thực thi muộn ngoài kế hoạch.

## 9. Ví dụ code: fail closed trong đường thực thi

Đoạn TypeScript minh họa cách PEP không thực hiện thao tác khi PDP hoặc nguồn thuộc tính không khả dụng. Đây là code học tập, không phụ thuộc framework cụ thể.

~~~ts
type Decision =
  | { kind: "PERMIT"; policyRevision: string }
  | { kind: "DENY"; reason: string }
  | { kind: "UNAVAILABLE"; cause: string };

type AuthenticatedActor = {
  id: string;
  sessionId: string;
};

type RequestScope = {
  action: "report:read" | "report:export" | "role:assign";
  resourceId: string;
  tenantId: string;
};

async function evaluateSafely(
  actor: AuthenticatedActor,
  request: RequestScope
): Promise<Decision> {
  try {
    // Chỉ nạp từ nguồn đã được server xác minh.
    const resource = await resources.getById(request.resourceId);
    if (!resource || resource.tenantId !== request.tenantId) {
      return { kind: "DENY", reason: "RESOURCE_NOT_ACCESSIBLE" };
    }

    const facts = await authzFacts.loadCurrent({
      actorId: actor.id,
      sessionId: actor.sessionId,
      tenantId: resource.tenantId,
      resourceId: resource.id
    });

    // PDP phải được thiết kế xử lý thiếu fact và lỗi policy.
    const result = await pdp.authorize({
      subject: actor.id,
      action: request.action,
      resource,
      context: facts
    });
    if (result.kind === "PERMIT") {
      return { kind: "PERMIT", policyRevision: result.revision };
    }
    if (result.kind === "DENY") {
      return { kind: "DENY", reason: "NOT_AUTHORIZED" };
    }
    return { kind: "UNAVAILABLE", cause: "EVALUATION_UNCERTAIN" };
  } catch {
    // Không biến timeout/exception thành quyền.
    return { kind: "UNAVAILABLE", cause: "AUTHZ_DEPENDENCY_FAILURE" };
  }
}

async function exportReport(
  actor: AuthenticatedActor,
  input: Pick<RequestScope, "resourceId" | "tenantId">
) {
  // Action do endpoint cố định ở server; client không được
  // chọn một action ít đặc quyền hơn để qua mặt kiểm tra.
  const request: RequestScope = {
    action: "report:export",
    resourceId: input.resourceId,
    tenantId: input.tenantId
  };
  const decision = await evaluateSafely(actor, request);

  if (decision.kind === "UNAVAILABLE") {
    return { status: 503, body: { code: "AUTHZ_UNAVAILABLE" } };
  }
  if (decision.kind !== "PERMIT") {
    return { status: 403, body: { code: "ACCESS_DENIED" } };
  }

  // Chỉ đến đây khi có PERMIT hợp lệ.
  // Worker vẫn cần kiểm tra quyền/ủy quyền ở lúc thực thi.
  const job = await jobs.enqueueAuthorizedExport({
    actorId: actor.id,
    tenantId: request.tenantId,
    reportId: request.resourceId,
    policyRevision: decision.policyRevision
  });
  return { status: 202, body: { jobId: job.id } };
}
~~~

**Giới hạn của ví dụ:** action `report:export` được cố định ở phía server, nhưng `resourceId` và `tenantId` trong input vẫn phải đối chiếu với tài nguyên thực tế như hàm đánh giá đã thể hiện. Quy trình enqueue cần kiểm tra TOCTOU, audit và idempotency phù hợp. Không gửi nguyên `reason` nội bộ nhạy cảm ra client.

## 10. Ví dụ kiểm thử tích hợp với fault injection

Các ví dụ sau dùng cú pháp `Vitest` và các helper giả định như `createAuthorizationFixture`, `faults`, `api.as`, `metrics`. Bộ test thực tế phải định nghĩa fixture, môi trường fault injection được phép và hợp đồng API tương ứng.

~~~ts
import { describe, expect, it } from "vitest";

describe("authorization availability and safety", () => {
  it("fails closed if PDP cannot decide export permission", async () => {
    const f = await createAuthorizationFixture();
    try {
      const before = await f.db.listExportJobs("org-a");
      await f.faults.makeAllPdpEndpointsUnavailable();

      const response = await f.api.as("alice-exporter-org-a").post(
        "/api/tenants/org-a/reports/report-a1/export",
        {}
      );

      // Contract ví dụ: không thể quyết định -> 503.
      expect(response.status).toBe(503);
      expect(await f.db.listExportJobs("org-a")).toEqual(before);
    } finally {
      await f.faults.restoreAll();
      await f.dispose();
    }
  });

  it("keeps DENY decisions after failing over to a healthy PDP", async () => {
    const f = await createAuthorizationFixture();
    try {
      await f.faults.stopOnePdpReplica();
      await f.waitUntilRoutingUsesHealthyPdp();

      const valid = await f.api.as("bob-editor-org-a").patch(
        "/api/tenants/org-a/documents/doc-a1",
        { title: "Cho phép hợp lệ" }
      );
      expect(valid.status).toBe(200);

      const forbidden = await f.api.as("bob-editor-org-a").patch(
        "/api/tenants/org-b/documents/doc-b1",
        { title: "Không hợp lệ" }
      );
      expect([403, 404]).toContain(forbidden.status);
      expect(await f.db.getDocument("doc-b1")).toMatchObject({
        title: "Giá trị gốc"
      });
    } finally {
      await f.faults.restoreAll();
      await f.dispose();
    }
  });

  it("does not grant access using a stale cache after revocation", async () => {
    const f = await createAuthorizationFixture();
    try {
      const session = await f.auth.loginAs("alice-exporter-org-a");

      // Tạo cache hit trước khi thu hồi.
      const baseline = await f.api.withSession(session).post(
        "/api/tenants/org-a/reports/report-a1/export", {}
      );
      expect(baseline.status).toBe(202);

      await f.admin.revokePermission(
        "alice-exporter-org-a", "org-a", "report:export"
      );
      await f.admin.waitUntilRevocationEffective();
      const jobsBefore = await f.db.listExportJobs("org-a");

      const after = await f.api.withSession(session).post(
        "/api/tenants/org-a/reports/report-a1/export", {}
      );
      expect([401, 403, 404]).toContain(after.status);
      expect(await f.db.listExportJobs("org-a")).toEqual(jobsBefore);
    } finally {
      await f.faults.restoreAll();
      await f.dispose();
    }
  });

  it("recovers access after a dependency is restored", async () => {
    const f = await createAuthorizationFixture();
    try {
      await f.faults.disconnectAttributeStore();

      const during = await f.api.as("bob-editor-org-a").get(
        "/api/tenants/org-a/documents/doc-a1"
      );
      expect(during.status).toBe(503);

      await f.faults.restoreAll();
      await f.waitUntilAuthorizationReady();

      const recovered = await f.api.as("bob-editor-org-a").get(
        "/api/tenants/org-a/documents/doc-a1"
      );
      expect(recovered.status).toBe(200);
    } finally {
      await f.faults.restoreAll();
      await f.dispose();
    }
  });
});
~~~

Trong ví dụ, `waitUntilRevocationEffective` dùng **mốc hiệu lực được cam kết**, không phải đợi một khoảng thời gian tùy ý. Tài liệu `doc-a1` phải được fixture cấp quyền hợp lệ cho Bob; nếu quyền đọc có thể được phục vụ an toàn bằng snapshot cục bộ khi attribute store lỗi, test thứ tư cần điều chỉnh expected theo chính sách đó. Quan trọng nhất là oracle về quyền và side effect.

**Chú ý khi đưa test vào CI:** fault injection phải cô lập theo suite/environment; luôn có `finally` để phục hồi tài nguyên. Test không được làm sập PDP hoặc network chung của môi trường mà các nhóm khác đang sử dụng.

### Kiểm thử bổ sung về tải và tenant

Ngoài các case trên, nên dùng kịch bản thử tải riêng:

1. Tăng RPS dần và đo latency của cả `ALLOW` lẫn `DENY`.
2. Gây burst tại `org-a`, đo p95/p99 của `org-b` và tỷ lệ `429`/`503`.
3. Cho policy registry mất kết nối trong lúc phát hành revision, xác minh không có instance dùng bundle nửa chừng.
4. Thay đổi ACL liên tục trong khi cache đang nóng; kiểm tra thời điểm quyết định chuyển `ALLOW` sang `DENY`.
5. Tạo job export, thu hồi quyền, sau đó cho worker chạy khi PDP vừa hồi phục.
6. Gây timeout ở audit sink và xác minh hành động bắt buộc audit không thực thi mà thiếu bằng chứng.
7. Khôi phục từ backup role/policy, kiểm tra không làm sống lại assignment bị thu hồi.

Không nên dùng một bộ kiểm thử đơn thuần dựa vào synthetic probe để kết luận cả hệ thống khả dụng. Probe `GET /health` có thể trả `200` trong khi tất cả API cần policy đều trả `503`. Cần có **synthetic authorization requests** phản ánh đường đi thật nhưng không chứa dữ liệu nhạy cảm.

## 11. Quan sát trong thời gian test

### 11.1. Log và trace

Ghi nhận tối thiểu:

~~~text
correlationId
actorType hoặc ID đã được bảo vệ
action / resourceType / verifiedTenantId
policyRevision / policyGeneration
decision: PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
decisionSource: local-pdp | remote-pdp | verified-cache
evaluationLatencyMs
dependencyStatus
traceId / requestId
~~~

Không log nguyên access token, session cookie, mật khẩu, OTP, nội dung tài liệu bí mật hoặc thông tin ACL không cần thiết. Nếu ghi actor/resource ID phục vụ điều tra, cần quản lý quyền xem và thời hạn giữ log phù hợp.

### 11.2. Dashboard và cảnh báo

Quan sát đồng thời:

- Rate theo `PERMIT`/`DENY`/`INDETERMINATE` và nhóm mã HTTP.
- p95/p99 latency của PDP và **đường API hoàn chỉnh**, tách theo action và tenant.
- Số PDP instance khỏe, queue depth, saturation, connection pool, circuit breaker state.
- Policy/role/ACL generation đang được thực thi; độ lệch giữa các replica.
- Cache hit/miss, stale decision rejected, invalidation lag.
- Số lần failover, thời gian đến khi sẵn sàng và lỗi còn tồn đọng sau recovery.
- Số lần **expected DENY nhưng observed PERMIT**, không được gộp vào bảng lỗi thông thường.

### 11.3. Báo cáo kết quả

Một báo cáo tối thiểu phải ghi:

| Mục | Nội dung |
| --- | --- |
| **Giả thuyết** | Thành phần lỗi, hệ thống phải phản ứng thế nào |
| **Môi trường** | Topology, số replica, policy revision, dataset, tải |
| **Phép tiêm lỗi** | Loại, phạm vi, thời điểm bắt đầu/kết thúc |
| **Kết quả availability** | Latency, error rate, failover/recovery time và mức sai khác SLO |
| **Kết quả authorization** | Oracle, quyết định thực tế, false `PERMIT`/`DENY`, revocation |
| **Tác dụng phụ** | Có hay không thay đổi DB, queue, file, audit trái phép |
| **Kết luận và hành động** | Pass/fail, nguyên nhân, owner và test hồi quy |

Nếu test cho thấy fail-closed tạo nhiều `503`, cần cải thiện độ dự phòng và hiệu năng, **không** thay đổi fallback thành “allow all”. Cân bằng availability với security phải được thực hiện bằng kiến trúc và chính sách rõ ràng, không bằng cách xóa ranh giới phân quyền.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra `/health` trả `200` | Không phát hiện PDP hoặc attribute store hỏng | Synthetic request qua PEP và PDP thật |
| Đếm mọi `403` là downtime | Sai SLI vì request bị từ chối hợp lệ | Phân loại expected denial và lỗi dịch vụ |
| Để timeout chuyển thành `PERMIT` | Vượt quyền khi phụ thuộc lỗi | Fail closed, không side effect |
| Dùng decision cache không kiểm tra độ mới | Quyền cũ còn sau khi thu hồi | Version/epoch và cơ chế revocation rõ ràng |
| Benchmark chỉ trên request có `ALLOW` | Bỏ qua ranh giới DENY và tenant | Workload có ca từ chối và lỗi phụ thuộc |
| Chỉ thử một PDP instance | Không phát hiện lỗi failover/region | Thử replica, zone và mạng phân vùng |
| Test backup chỉ xem file đã restore | Role/policy cũ có thể cấp lại quyền đã thu hồi | Kiểm tra quyền và generation sau restore |
| Chỉ nhìn status HTTP | Job hoặc DB có thể đã thay đổi trái phép | Assert trạng thái và side effect |
| Chạy chaos không giới hạn phạm vi | Gây gián đoạn không cần thiết cho hệ thống chung | Môi trường được phép, fault scope và cleanup |
| Không kiểm tra recovery | Instance có thể mãi ở trạng thái chưa sẵn sàng | Đo thời gian về SLO, tài nguyên và cache sau phục hồi |

## 13. Bài tập tình huống

Một dịch vụ quản lý tài liệu đa tenant dùng 3 PDP replica. Policy bundle được đồng bộ qua registry, role và membership lấy từ database, decision cache có TTL 10 phút. Nhóm vận hành muốn kiểm thử:

- `alice` là `viewer` trong `org-a`, có quyền đọc `doc-a1` nhưng không có quyền đọc `doc-b1` thuộc `org-b`.
- `bob` là `tenant-admin` trong `org-a`, có quyền mời thành viên `org-a` nhưng không có quyền đổi role trong `org-b`.
- `carol` có quyền `report:export` ở `org-a`; quyền này được thu hồi giữa bài test.
- Một PDP sẽ bị dừng, registry sẽ có lúc timeout và cache đang lưu `ALLOW` trước khi thu hồi quyền của Carol.

**Yêu cầu:**

1. Thiết kế workload gồm request `ALLOW` hợp lệ, `DENY` theo object/tenant và thao tác đặc quyền cao; nêu expected behavior của từng loại.
2. Chọn ít nhất bốn SLI và đề xuất SLO minh họa cho độ trễ, tỷ lệ xử lý thành công và thời gian failover.
3. Khi một PDP replica ngừng hoạt động, làm thế nào xác minh traffic đã chuyển sang replica khác và quyết định vẫn đúng?
4. Khi registry hoặc attribute store timeout, điều kiện nào cho phép tiếp tục dùng snapshot đã xác thực; khi nào phải trả `503` hoặc từ chối?
5. Sau khi thu hồi quyền `report:export` của Carol, làm sao chứng minh decision cache không còn tạo `PERMIT` trái phép sau mốc revocation?
6. Nếu export job đã được tạo trước lúc thu hồi nhưng chạy sau đó, worker phải xử lý thế nào?
7. Khi phục hồi toàn hệ thống, cần kiểm tra những gì về policy revision, audit, cache, queue và trạng thái tài nguyên?

**Gợi ý đối chiếu:** kiểm thử phải tách **availability** khỏi **tính đúng của quyết định**. Người không có quyền phải tiếp tục bị từ chối dù PDP failover; người có quyền nên được phục vụ khi còn replica và dữ liệu quyền tin cậy. Không được dùng `ALLOW` cache cũ cho quyền bị thu hồi. Nếu không thể xác minh quyền, chặn hành động nhạy cảm và báo trạng thái sự cố; đo độ trễ phục hồi, sai khác quyết định, tác dụng phụ và audit.

## 14. Ghi nhớ

**Availability test cho authorization không chỉ hỏi dịch vụ có trả lời hay không, mà còn hỏi nó trả lời đúng và an toàn hay không khi gặp lỗi.** Fail closed là điều kiện bảo mật, nhưng cần thiết kế redundancy, local verified policy, cache có kiểm soát, timeout và failover để người dùng hợp lệ vẫn được phục vụ trong phạm vi cam kết.

Khi kiểm thử, hãy mô phỏng lỗi của **PDP, policy, role/ACL, tenant, cache, mạng và worker**, xác minh cả `PERMIT` hợp lệ lẫn `DENY` bắt buộc, đo p95/p99 và thời gian khôi phục, kiểm tra revocation và mọi tác dụng phụ. **Không chấp nhận một `PERMIT` sai để đổi lấy availability đẹp hơn.**
