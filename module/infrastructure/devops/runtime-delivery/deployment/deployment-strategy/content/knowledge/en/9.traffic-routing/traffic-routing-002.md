# Phân biệt định tuyến theo trọng số với phân chia nhóm người dùng cố định

> **Chương: Điều phối lưu lượng.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này phân biệt hai cách đưa traffic đến phiên bản mới: **weighted routing phân bổ theo tỷ lệ request/kết nối**, còn **fixed cohort routing gán một nhóm người dùng ổn định vào cùng phiên bản trong suốt đợt phát hành**.

## 1. Hai câu hỏi khác nhau khi chia traffic

Khi nói “cho Canary 10% traffic”, cần làm rõ 10% của đại lượng nào:

- 10% request?
- 10% kết nối?
- 10% phiên đăng nhập?
- 10% người dùng?
- 10% tenant/tài khoản doanh nghiệp?

Các cách hiểu này không tương đương. Một người dùng gửi 100 request có thể tạo ra lượng traffic lớn hơn hàng trăm người dùng chỉ gửi một request. Nếu hệ thống định tuyến độc lập từng request, một người dùng có thể lúc đi vào Stable, lúc đi vào Canary. Nếu hệ thống gán cohort theo user ID, người dùng đó sẽ được giữ trong cùng nhóm trong suốt thời gian assignment còn hiệu lực.

Hai phương pháp thường được dùng:

**Weighted routing (định tuyến theo trọng số):** router chia request hoặc kết nối giữa nhiều đích theo tỷ lệ cấu hình, ví dụ Stable 90%, Canary 10%. Mỗi lần chọn đích có thể độc lập tùy loại router và chính sách affinity.

**Fixed cohort routing (định tuyến theo nhóm cố định):** hệ thống gán một định danh ổn định như user ID, tenant ID hoặc cookie vào một nhóm. Tất cả request phù hợp của định danh đó được định tuyến đến cùng phiên bản, ví dụ 10% người dùng thuộc cohort Canary, 90% thuộc cohort Stable.

Weighted routing trả lời “bao nhiêu traffic đi tới mỗi phiên bản?”. Fixed cohort routing trả lời “những ai được trải nghiệm phiên bản nào?”. Khi chọn giải pháp, phải xác định mục tiêu là giới hạn tải, giảm blast radius, giữ trải nghiệm nhất quán hay thực hiện một thí nghiệm sản phẩm.

## 2. Weighted routing hoạt động như thế nào?

Router dùng trọng số để chọn backend cho mỗi đơn vị định tuyến mà nó hỗ trợ. Với HTTP layer 7, đơn vị đó thường là request; với TCP/load balancer layer 4, việc phân bổ có thể xảy ra theo connection. Phải kiểm tra tài liệu và cấu hình của router cụ thể.

Ví dụ:

```text
Traffic vào router
      |
      +-- 90% request theo trọng số --> Stable v2.4
      |
      +-- 10% request theo trọng số --> Canary v2.5
```

Nếu việc chọn đích độc lập theo từng request, một user có thể trải nghiệm cả hai phiên bản:

```text
User A: request 1 -> Stable
        request 2 -> Stable
        request 3 -> Canary
        request 4 -> Stable

User B: request 1 -> Canary
        request 2 -> Stable
        request 3 -> Stable
```

Điều này hữu ích khi muốn kiểm tra hành vi của phiên bản mới dưới một tỷ lệ tải nhất định. Tuy nhiên, nó có thể gây trải nghiệm không nhất quán nếu phiên bản thay đổi giao diện, session format, API response hoặc trạng thái người dùng.

### 2.1. Tỷ lệ cấu hình là tỷ lệ kỳ vọng

Với weighted random routing 90/10, trong một cửa sổ ngắn số request thực tế đến Canary không nhất thiết đúng 10%. Tỷ lệ càng ít request thì dao động tương đối càng lớn. Khi traffic đủ lớn và cách chọn đích không bị affinity làm lệch, tỷ lệ quan sát thường tiến gần tỷ lệ cấu hình.

Ví dụ, nếu có 100 request và mỗi request độc lập có xác suất 10% vào Canary:

- Số request Canary kỳ vọng: 10.
- Độ lệch chuẩn xấp xỉ: (sqrt{100 	imes 0,1 	imes 0,9} = 3) request.
- Quan sát 7 hoặc 13 request Canary trong một mẫu nhỏ không tự chứng minh router sai cấu hình.

Đừng coi weight là cam kết chính xác về số request trong từng phút. Đo traffic thực tế, kiểm tra sample size và điều kiện affinity.

### 2.2. Một người dùng có thể gặp cả hai phiên bản

Nếu một user gửi nhiều request và mỗi request được chia độc lập theo tỷ lệ 90/10, xác suất user đó gặp Canary ít nhất một lần sau (n) request là:

[
P(	ext{gặp Canary}) = 1 - (1 - 0,1)^n
]

Ví dụ, sau 20 request, xác suất gặp Canary ít nhất một lần là khoảng 87,8%, dù weight chỉ là 10%. Vì thế, “10% traffic” không có nghĩa “10% user được thử nghiệm”.

Weighted routing có thể phù hợp với API stateless, nơi các request độc lập và hai phiên bản tương thích. Nếu một phiên hoặc người dùng cần hành vi nhất quán, hãy cân nhắc cohort assignment hoặc affinity ở đúng tầng.

## 3. Fixed cohort routing hoạt động như thế nào?

Fixed cohort routing gán định danh vào một nhóm ổn định. Ví dụ, hệ thống lấy user ID đã xác thực, tính bucket bằng hash có salt ổn định, rồi quyết định user thuộc Stable hay Canary.

Một cách minh họa:

```text
bucket = HMAC-SHA256(cohort_secret, stable_user_id) mod 10000

if bucket < 1000:
    cohort = CANARY       # 10% bucket
else:
    cohort = STABLE       # 90% bucket
```

Kết quả:

- Cùng một user ID và cùng cohort configuration tạo ra cùng bucket.
- Request tiếp theo của user tiếp tục vào cùng cohort.
- Có thể mở rộng Canary từ 5% lên 10% bằng cách tăng ngưỡng bucket, giữ nguyên salt để cohort cũ vẫn nằm trong nhóm Canary.
- Không cần lưu danh sách user ID thô nếu hệ thống có thể tính assignment nhất quán; secret/salt và logic assignment vẫn phải được bảo vệ, quản lý version.

Đây là ví dụ thuật toán, không phải đoạn code production hoàn chỉnh. Cần xử lý định danh vắng mặt, thay đổi secret, tenant, cookie, phiên bản policy và yêu cầu bảo mật.

### 3.1. Ví dụ phân nhóm cố định

```text
User ID      Bucket      Cohort       Mọi request trong release
user-101     0042        Canary       -> v2.5
user-205     2371        Stable       -> v2.4
user-330     0875        Canary       -> v2.5
user-404     9320        Stable       -> v2.4
```

Trong mô hình này, cùng một người dùng không bị đổi phiên bản giữa các request chỉ vì router bốc thăm lại. Điều này đặc biệt hữu ích khi:

- UI hoặc workflow cần nhất quán trong cả phiên.
- Session/token được tạo theo format riêng của phiên bản.
- Muốn so sánh tỷ lệ chuyển đổi hoặc hành vi giữa nhóm control và treatment.
- Cần giới hạn blast radius theo tenant hoặc tài khoản.

### 3.2. Cohort cố định không đồng nghĩa sticky session tới một Pod

Cần phân biệt ba khái niệm:

| Khái niệm | Gắn người dùng với | Mục đích |
| --- | --- | --- |
| Fixed cohort | Một phiên bản/release hoặc nhóm thử nghiệm | Giữ trải nghiệm cùng phiên bản và so sánh nhóm |
| Session affinity/sticky session | Một backend instance hoặc Pod trong một thời gian | Giữ session/cache cục bộ ở cùng backend |
| Weighted routing | Một tỷ lệ traffic đến mỗi đích | Điều chỉnh tải và tăng dần mức tiếp xúc phiên bản mới |

Một user có thể được gán cố định vào Canary nhưng mỗi request vẫn được load balancer phân phối tới các Pod khác nhau bên trong nhóm Canary. Ngược lại, sticky session tới một Pod không tự bảo đảm Pod đó thuộc phiên bản Canary; nó chỉ giữ client ở backend đã chọn.

Kubernetes Service có `sessionAffinity: ClientIP` có thể giữ traffic từ một client IP tới endpoint trong phạm vi cấu hình, nhưng đây không phải fixed cohort theo user:

- Nhiều người dùng sau cùng NAT/proxy có thể dùng chung IP.
- IP của người dùng di động có thể thay đổi.
- Một user có thể dùng nhiều thiết bị hoặc mạng.
- Nó gắn với backend endpoint, không phải một release cohort có kiểm soát.

Vì vậy, không dùng `ClientIP` như một thay thế mặc định cho cohort assignment.

## 4. So sánh weighted routing và fixed cohorts

| Tiêu chí | Weighted routing | Fixed cohort routing |
| --- | --- | --- |
| Đơn vị phân bổ | Request, connection hoặc đơn vị router hỗ trợ | User, tenant, account, device hoặc session ID |
| Tính ổn định của trải nghiệm | Có thể đổi phiên bản giữa các request | Giữ cùng cohort theo định danh trong thời gian policy có hiệu lực |
| Điều khiển tải | Trực tiếp theo weight, nhưng tỷ lệ thực tế có dao động | Giới hạn theo nhóm người dùng; request volume có thể lệch do user activity |
| Phù hợp | API stateless, kiểm tra năng lực, progressive delivery theo traffic | Workflow có trạng thái, UI nhất quán, thí nghiệm theo người dùng |
| Đo lường | Metric theo version và request | Metric theo cohort, user/tenant và version |
| Rủi ro chính | Một user gặp hai phiên bản; sample ngắn dao động | Nhóm bị lệch tải, assignment không ổn định hoặc định danh thiếu |
| Mở rộng | Tăng weight theo bước | Nới ngưỡng bucket hoặc thay đổi tỷ lệ assignment có kiểm soát |
| Rollback | Đặt weight Canary về 0 | Kill switch/override để mọi cohort Canary chuyển về Stable |

Không có phương pháp nào luôn tốt hơn. Có thể kết hợp cả hai: trước tiên gán một cohort cố định nhỏ vào thử nghiệm, sau đó dùng weighted routing trong nhóm đó để kiểm tra tải. Khi kết hợp, cần định nghĩa rõ mẫu số của mỗi tỷ lệ để tránh vô tình nhân hai tỷ lệ hoặc mở rộng lớn hơn dự kiến.

## 5. Chọn đơn vị cohort phù hợp

Định danh dùng để gán cohort phải phù hợp với cách hệ thống lưu trạng thái và cách người dùng trải nghiệm sản phẩm.

| Đơn vị | Khi phù hợp | Điểm cần lưu ý |
| --- | --- | --- |
| User ID | Ứng dụng có đăng nhập và trạng thái theo từng user | Một user nhiều thiết bị cần cùng assignment |
| Tenant/account ID | SaaS B2B, nhiều người trong cùng tổ chức dùng chung dữ liệu | Một tenant lớn có thể chiếm tỷ lệ traffic rất lớn |
| Session ID | Người dùng ẩn danh, trải nghiệm chỉ cần nhất quán trong một phiên | Session hết hạn hoặc đổi thiết bị sẽ được gán lại |
| Device ID/cookie | Ứng dụng công khai chưa đăng nhập | Xóa cookie, đổi trình duyệt hoặc thiết bị có thể đổi cohort |
| Organization/project ID | Hệ thống nhiều nhóm cùng chia sẻ tài nguyên | Cần tránh chia một đơn vị nghiệp vụ qua hai phiên bản |

Ví dụ, một tenant có nhiều nhân viên cùng sửa một hồ sơ. Nếu chia theo user, một số nhân viên có thể vào Blue, số khác vào Green và cùng thao tác trên dữ liệu chung. Nếu API contract hoặc workflow giữa hai bản khác nhau, điều này tạo lỗi phối hợp. Gán theo tenant có thể phù hợp hơn để cả tổ chức dùng cùng phiên bản.

Tuy nhiên, gán theo tenant có thể tạo nhóm không cân bằng: một tenant lớn chiếm 30% request dù chỉ là 1% số tenant. Cần đánh giá cả số đơn vị lẫn khối lượng traffic và blast radius.

## 6. Thiết kế cohort assignment ổn định

### 6.1. Dùng định danh ổn định và hash có kiểm soát

Một thuật toán assignment nên có:

- Định danh ổn định, không dùng giá trị dễ thay đổi như IP nếu không có lý do rõ.
- Salt/secret được giữ ổn định trong suốt rollout.
- Không dùng raw user ID làm header/cookie công khai nếu không cần.
- Bucket space đủ lớn để điều chỉnh tỷ lệ mịn.
- Version của policy để biết user được gán theo quy tắc nào.
- Kill switch ưu tiên cao hơn assignment bình thường.

Ví dụ logic:

```python
def assign_cohort(user_id, secret, canary_threshold):
    digest = hmac_sha256(secret, user_id)
    bucket = int.from_bytes(digest[:8], "big") % 10000
    return "canary" if bucket < canary_threshold else "stable"

# 5%: threshold = 500
# 10%: threshold = 1000 (giữ nguyên secret)
# 25%: threshold = 2500 (giữ nguyên secret)
```

Ví dụ này dùng HMAC để assignment khó bị người dùng chủ động lựa chọn bằng cách thử ID. Trong production cần dùng thư viện crypto chuẩn, quản lý secret, encoding và version policy nhất quán giữa mọi gateway/service.

Nếu đổi secret hoặc thay cách chuẩn hóa user ID giữa các bước, nhiều người có thể đổi cohort dù tỷ lệ cấu hình chỉ tăng nhẹ. Khi cần thay thuật toán, tạo một migration/experiment version rõ ràng và đo lượng cohort churn.

### 6.2. Giữ cohort khi tăng tỷ lệ

Để mở rộng từ 5% lên 10% mà không chuyển người đang ở Canary về Stable:

1. Giữ nguyên hash key và bucket function.
2. Giữ nguyên thứ tự bucket.
3. Tăng threshold từ 500 lên 1.000 trên bucket 0–9.999.
4. Chỉ thêm người có bucket từ 500 đến 999 vào Canary.
5. Theo dõi số user mới được thêm và traffic thực tế.

Không tính hash theo `user_id + current_weight`, vì thay weight sẽ thay bucket và làm cohort cũ bị xáo trộn.

### 6.3. Xử lý người dùng chưa đăng nhập

Với người dùng anonymous, có thể cấp một cohort token ngẫu nhiên, ký số hoặc lưu assignment phía server. Cần:

- Không tin header `x-release-cohort` do client tự gửi.
- Gateway xóa header do bên ngoài cung cấp rồi tự tạo header nội bộ sau khi xác thực assignment.
- Cookie chỉ chứa token/assignment không nhạy cảm, có chữ ký và thời hạn rõ.
- Khi user đăng nhập, xác định chính sách hợp nhất assignment giữa anonymous và authenticated identity.
- Nếu không thể xác định định danh, dùng fallback đã định nghĩa hoặc route về Stable.

Không đưa email, số điện thoại, access token hoặc thông tin cá nhân vào cookie/header chỉ để phân nhóm. Ghi assignment cần tuân theo chính sách privacy, consent và retention của sản phẩm.

## 7. Ví dụ weighted routing trên Istio

Kubernetes Service cơ bản không cung cấp weighted traffic split giữa hai phiên bản. Có thể dùng service mesh hoặc ingress/gateway hỗ trợ. Ví dụ dưới đây dùng Istio DestinationRule để định nghĩa hai subset và VirtualService để chia request 90/10.

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: checkout
  namespace: production
spec:
  host: checkout
  subsets:
    - name: stable
      labels:
        track: stable
    - name: canary
      labels:
        track: canary
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: checkout
  namespace: production
spec:
  hosts:
    - checkout
  http:
    - route:
        - destination:
            host: checkout
            subset: stable
          weight: 90
        - destination:
            host: checkout
            subset: canary
          weight: 10
```

Hai Deployment cần có label `track: stable` và `track: canary`; các subset phải khớp label thực tế. Weight ở đây chia HTTP traffic theo cơ chế routing của Istio. Không nên hiểu đây là “10% user cố định”; một user có thể được định tuyến tới hai subset ở các request khác nhau nếu không có cohort policy riêng.

Thay đổi weight theo từng bước 95/5, 90/10, 75/25, 50/50, 0/100 và quan sát metric sau mỗi lần. Trước khi áp dụng, kiểm tra version API Istio, namespace, gateway/host, destination và route precedence.

## 8. Ví dụ fixed cohort routing qua gateway

Để gán user cố định vào một release, một gateway đáng tin cậy có thể:

1. Xác thực user hoặc lấy tenant ID.
2. Tính bucket bằng HMAC theo release policy.
3. Gắn header nội bộ `x-release-cohort: canary` hoặc `stable`.
4. Chuyển request tới router nội bộ.
5. Router định tuyến dựa trên header đã được gateway tạo.

VirtualService minh họa:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: checkout-cohort
  namespace: production
spec:
  hosts:
    - checkout
  http:
    - match:
        - headers:
            x-release-cohort:
              exact: canary
      route:
        - destination:
            host: checkout
            subset: canary
    - route:
        - destination:
            host: checkout
            subset: stable
```

Đây chỉ là phần routing; nó giả định gateway đã xác thực và ghi đè header. Nếu client có thể tự gửi `x-release-cohort: canary`, người dùng có thể tự đưa mình vào phiên bản thử nghiệm hoặc làm sai kết quả đo. Phải xóa header inbound ở trust boundary, tạo header mới từ assignment đáng tin cậy và bảo vệ đường truy cập trực tiếp tới service.

Đối với rollout thật, cần ưu tiên emergency override: khi abort, router phải đưa tất cả request về Stable dù cookie/header cũ vẫn ghi cohort Canary. Không để assignment cũ thắng kill switch.

## 9. Đo lường và so sánh kết quả đúng cách

### 9.1. Weighted routing: đo theo request và phiên bản

Theo dõi:

- Request count thực tế theo Stable/Canary.
- Error rate, latency và saturation theo phiên bản.
- Endpoint, region, client type và loại giao dịch.
- Retry, reset, timeout và request bị route lại.

Đảm bảo tổng traffic được phân loại đầy đủ. Nếu request không có version label hoặc telemetry bị mất, không nên tính nó vào cohort pass.

### 9.2. Fixed cohort: đo theo người dùng/tenant

Theo dõi:

- Số user/tenant được gán vào từng cohort.
- Tỷ lệ assignment thực tế so với policy.
- Request, doanh thu hoặc giao dịch trên mỗi user/tenant.
- Tỷ lệ lỗi và chuyển đổi theo cohort.
- Cohort churn: user bị chuyển nhóm ngoài dự kiến.
- Phân bố cohort theo region, platform, plan hoặc loại khách hàng.

Khi đánh giá thí nghiệm, đơn vị phân tích phải khớp với đơn vị randomization. Nếu gán theo tenant, không coi từng request hay từng nhân viên trong cùng tenant là quan sát độc lập. Nếu gán theo user, cần xử lý nhiều request của cùng user và các hiệu ứng tương quan.

### 9.3. Traffic share khác với user share

Ví dụ:

| Nhóm | Số user | Request/user trung bình | Tổng request |
| --- | ---: | ---: | ---: |
| Canary | 100 | 100 | 10.000 |
| Stable | 900 | 10 | 9.000 |
| **Tổng** | **1.000** | — | **19.000** |

Canary chỉ có 10% user nhưng tạo ra khoảng 52,6% request. Nếu mục tiêu là thử 10% user, đây vẫn đúng theo assignment; nếu mục tiêu là giới hạn 10% tải, nó không đạt. Ngược lại, một nhóm ít hoạt động có thể chỉ tạo ra rất ít request dù chiếm 10% user.

Do đó, cần có hai guardrail riêng:

- **Exposure:** bao nhiêu user/tenant đã được gán vào Canary?
- **Load:** bao nhiêu request, CPU, database query hoặc side effect đang đến từ Canary?

## 10. Kết hợp weighted routing với fixed cohorts

Hai phương pháp có thể được dùng cùng nhau nếu mục tiêu được định nghĩa rõ.

Ví dụ:

1. Gán cố định 10% tenant vào cohort thử nghiệm.
2. Trong cohort đó, chỉ đưa 50% request tới Green để kiểm tra một tính năng rủi ro.
3. 90% tenant còn lại luôn dùng Stable.

Tỷ lệ user exposure là 10%; tỷ lệ request toàn hệ thống phụ thuộc mức hoạt động của nhóm tenant được chọn và weight 50% bên trong cohort. Không thể nhân 10% × 50% rồi mặc định traffic Canary là 5% nếu traffic giữa các tenant không đồng đều.

Khi kết hợp, hãy vẽ rõ thứ tự:

```text
Request
  |
  v
Emergency kill switch?
  | no
  v
Resolve trusted user/tenant cohort
  |
  +-- Stable cohort --------------------> Stable
  |
  +-- Canary cohort
          |
          v
      Apply internal weight
          |
          +-- Stable share ------------> Stable
          |
          +-- Canary share ------------> Canary
```

Kill switch phải có ưu tiên cao nhất. Khi abort, mọi request phải về Stable ngay cả khi assignment vẫn lưu cohort Canary.

## 11. Rollback khi dùng fixed cohorts

Với weighted routing, rollback thường đặt weight Canary về 0. Với fixed cohort, còn phải xử lý assignment đã lưu:

1. Kích hoạt kill switch ở gateway/router.
2. Override mọi cohort Canary về Stable, kể cả cookie hoặc mapping cũ.
3. Xác minh route mới đã áp dụng trên tất cả gateway/region.
4. Drain kết nối đang tồn tại tới Canary.
5. Tắt worker/scheduler và side effect của phiên bản mới.
6. Kiểm tra Stable có thể đọc dữ liệu do Canary ghi.
7. Giữ lại assignment và release metadata để điều tra, không xóa audit trail.

Không nhất thiết phải xóa cookie/mapping ngay. Giữ dấu vết assignment giúp điều tra user nào đã tiếp xúc với Canary; kill switch mới là cơ chế quyết định routing. Khi mở lại rollout, cần tạo release policy mới hoặc bật lại theo quy trình có phê duyệt.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Gọi weighted 10% là 10% user | Hiểu sai phạm vi exposure | Ghi rõ mẫu số là request, connection hay user |
| Dùng weight ở L4 nhưng nghĩ là per-request | Một connection dài có thể mang nhiều request tới cùng backend | Xác minh đơn vị định tuyến của LB |
| Gán cohort theo IP | Nhiều user chung IP hoặc một user đổi IP | Dùng user/tenant ID hoặc token phù hợp |
| Đổi hash salt mỗi bước | User đổi cohort liên tục | Giữ assignment key và bucket function ổn định |
| Header cohort do client tự gửi | Người dùng tự chọn phiên bản, sai kết quả đo | Strip header inbound và chỉ gateway tin cậy được phép gắn |
| Sticky session nhầm với cohort | User có thể ở cùng Pod nhưng không cùng release | Phân biệt backend affinity và release assignment |
| Chỉ đo request count | Bỏ qua user exposure hoặc tải lệch | Đo cả user/tenant share và request/resource share |
| Chia cohort theo user trong hệ thống chia sẻ tenant | Cùng tổ chức dùng hai contract khác nhau | Cân nhắc assignment theo tenant |
| Rollback chỉ đặt weight 0 | User có assignment Canary vẫn có thể bị route sai ở nơi khác | Kill switch override ở trust boundary |
| Không kiểm tra dữ liệu | Stable không đọc được record Canary tạo | Contract test và rollback compatibility |

## 13. Bài thực hành: chọn cách chia traffic

### Bối cảnh

Một nền tảng SaaS có 2.000 tenant. Mỗi tenant có nhiều người dùng cùng thao tác trên dữ liệu chung. Nhóm muốn phát hành phiên bản mới của workflow tạo hóa đơn. Bản mới thay đổi giao diện và thêm trạng thái hóa đơn `REVIEW_REQUIRED`. Một số tenant có khối lượng giao dịch cao hơn nhiều so với phần còn lại.

Yêu cầu:

- Không để người trong cùng tenant nhìn thấy hai workflow khác nhau.
- Ban đầu chỉ thử nghiệm 5% tenant.
- Không để Canary chiếm quá 15% tổng request hoặc gây quá tải database.
- Có thể tăng dần lên 10%, 25% tenant nếu guardrail đạt.
- Khi abort, mọi tenant phải quay về Stable.

### Nhiệm vụ

1. Chọn weighted routing, fixed cohort hay kết hợp cả hai.
2. Chọn định danh để gán cohort và giải thích vì sao.
3. Đề xuất cách giữ cohort ổn định khi tăng 5% → 10% → 25%.
4. Thiết kế guardrail riêng cho tenant exposure và request/resource load.
5. Xác định cách xử lý tenant lớn có traffic chiếm tỷ trọng cao.
6. Kiểm tra Blue/Stable có đọc được trạng thái `REVIEW_REQUIRED` trước khi cho phép rollback.
7. Viết hành vi kill switch để mọi tenant được route về Stable.

### Gợi ý lời giải

Nên gán cohort theo tenant ID để toàn bộ người dùng trong cùng tổ chức dùng một workflow. Dùng hash bucket ổn định để tăng threshold từ 500 lên 1.000 rồi 2.500 trên 10.000 bucket, giữ nguyên salt. Vì tenant lớn có thể tạo nhiều traffic, cần giới hạn request share và database load riêng; có thể đưa tenant có traffic lớn vào nhóm riêng hoặc chọn cohort phân tầng theo kích thước/region để tránh mẫu mất cân bằng.

Do Green ghi trạng thái `REVIEW_REQUIRED`, phải cập nhật và kiểm thử Stable để đọc đúng trạng thái đó trước khi cho phép rollout. Nếu Stable chưa hiểu trạng thái mới, không thể coi chuyển traffic về Stable là rollback an toàn. Kill switch phải override mọi assignment và route 100% về Stable; sau đó kiểm tra dữ liệu và side effect trước khi mở lại chức năng ghi.

## 14. Checklist lựa chọn và nghiệm thu

### Trước khi chọn cách chia

- [ ] Đã xác định đơn vị muốn giới hạn: request, connection, user, tenant hay session.
- [ ] Đã xác định router thực hiện split ở L4 hay L7.
- [ ] Đã xác định user có thể gặp nhiều phiên bản trong cùng phiên hay không.
- [ ] Đã chọn định danh cohort ổn định và chính sách cho anonymous user.
- [ ] Đã xác định tỷ lệ user exposure và tỷ lệ request/resource load riêng.
- [ ] Đã kiểm tra data/API/session compatibility giữa các phiên bản.

### Trước khi mở rộng

- [ ] Weight/cohort assignment thực tế khớp policy.
- [ ] Stable và Canary có metric riêng, đủ sample.
- [ ] Cohort không bị đổi ngoài dự kiến giữa các bước.
- [ ] Không có tenant/user bị chia qua hai phiên bản trái yêu cầu.
- [ ] Capacity và dependency chịu được traffic dự kiến.
- [ ] Có kill switch đưa tất cả request về Stable.

### Khi rollback

- [ ] Kill switch override assignment và weight.
- [ ] Tất cả gateway/region đã áp dụng routing về Stable.
- [ ] Connection cũ đã drain theo deadline.
- [ ] Worker, scheduler và consumer Canary đã được cô lập.
- [ ] Stable đọc được dữ liệu Canary đã ghi.
- [ ] Metric và giao dịch nghiệp vụ đã phục hồi.
- [ ] Audit assignment và release metadata được giữ lại.

## Ghi nhớ

Weighted routing phân bổ traffic theo trọng số ở đơn vị mà router hỗ trợ; fixed cohort routing gán user/tenant/session vào một phiên bản ổn định. **10% request không đồng nghĩa 10% người dùng**, và 10% người dùng cũng không đồng nghĩa 10% tải.

Chọn weighted routing khi cần kiểm soát tỷ lệ request hoặc tải và các request có thể độc lập. Chọn fixed cohorts khi cần giữ trải nghiệm nhất quán hoặc đánh giá theo người dùng/tổ chức. Nếu kết hợp, định nghĩa rõ thứ tự assignment, tỷ lệ và mẫu số. Dù chọn cách nào, vẫn phải đo traffic thực, bảo vệ dữ liệu dùng chung và có kill switch đưa toàn bộ traffic về Stable.
