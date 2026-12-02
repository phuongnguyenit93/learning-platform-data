# Phân biệt triển khai phần mềm, phát hành tính năng và chuyển lưu lượng

> **Chương:** Tổng quan chiến lược  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Ngữ cảnh học tập:** So sánh Recreate, Rolling Update, Blue-Green, Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, health check, quan sát phát hành, tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích chính xác **triển khai phần mềm (deployment)**, **phát hành tính năng (feature release)** và **chuyển lưu lượng (traffic shifting/routing)**; chỉ ra chúng giải quyết những câu hỏi khác nhau.
2. Phân biệt **phiên bản đã được triển khai**, **phiên bản thực sự đang nhận request** và **tính năng đã được bật**.
3. Mô tả cách kết hợp Kubernetes Deployment/Service/Gateway với feature flag trong Rolling Update, Blue-Green và Canary.
4. Chọn cơ chế dừng hoặc rollback phù hợp cho lỗi mã nguồn, lỗi định tuyến, lỗi hành vi tính năng hoặc dữ liệu không tương thích.
5. Thiết kế một quy trình phát hành có điều kiện sức khỏe, số liệu quan sát và điểm khôi phục rõ ràng.

## 2. Ba câu hỏi khác nhau trong một lần đưa thay đổi đến người dùng

Giả sử `checkout-api:v1` đang phục vụ đơn hàng. Phiên bản `v2` chứa mã tính khuyến mãi mới. Đội vận hành muốn thử cho một nhóm người dùng trước khi mở rộng.

Ba quyết định có thể tách rời:

- **Triển khai phần mềm:** “Mã nguồn/image `v2` đã có mặt và chạy ở môi trường production chưa?”
- **Chuyển lưu lượng:** “Request đang được gửi đến `v1` hay `v2`, với tỷ trọng hoặc quy tắc chọn backend nào?”
- **Phát hành tính năng:** “Người dùng nào thực sự thấy hoặc sử dụng cách tính khuyến mãi mới?”

Ví dụ, `v2` đã chạy trên 3 Pod ở production nhưng Gateway vẫn gửi **100% request đến `v1`** và feature flag `new_promotion` đang **OFF**. Kết quả: **đã triển khai mã `v2`**, nhưng **chưa cho `v2` nhận traffic**, và **chưa phát hành tính năng**. Đó là trạng thái hợp lệ và thường hữu ích cho smoke test trước khi mở rộng.

Điều ngược lại cũng có thể xảy ra: toàn bộ traffic đã sang `v2`, nhưng tính năng `new_promotion` vẫn OFF. Người dùng chạy trên binary mới song tiếp tục nhận hành vi cũ. Chỉ khi bật flag theo điều kiện thích hợp, hành vi mới xuất hiện.

> **Ghi nhớ:** *Code có mặt ở production* khác với *request được gửi tới code đó* và khác với *người dùng được bật một tính năng trong code*.

### Bảng phân biệt nhanh

| Khía cạnh | Triển khai phần mềm | Chuyển lưu lượng | Phát hành tính năng |
|---|---|---|---|
| **Đối tượng được thay đổi** | Phiên bản ứng dụng, Pod, container, revision, cấu hình runtime | Điểm đến hoặc tỷ lệ của request giữa các backend/version | Hành vi được mở cho người dùng, tài khoản, nhóm hoặc điều kiện |
| **Câu hỏi cốt lõi** | “Bản mới có chạy được không?” | “Request đang đến bản nào?” | “Ai được sử dụng hành vi mới?” |
| **Công cụ thường dùng** | CI/CD, Kubernetes Deployment, Helm, cloud revision | Service selector, Gateway/Ingress, load balancer, service mesh | Feature flag SDK/service, cấu hình ứng dụng, rule theo cohort |
| **Đơn vị thay đổi** | Image tag/digest, replica, manifest, deployment revision | Route, backend, trọng số, header/cookie | Flag, rule targeting, phần trăm tài khoản hoặc người dùng |
| **Kiểm chứng chính** | Pod Ready, startup, rollout status, application health | Distribution của request, lỗi trên mỗi backend, kết nối hiện tại | Adoption, conversion, lỗi theo flag/variant, tác động nghiệp vụ |
| **Phản ứng khi có lỗi** | Dừng/undo rollout hoặc triển khai lại image trước | Chuyển route về backend an toàn | Tắt flag hoặc thu hẹp cohort |
| **Hạn chế** | Rollback image không sửa dữ liệu đã ghi sai | Đổi route không thu hồi tác động đã xảy ra | Tắt flag không khắc phục schema hỏng hay lỗi nền tảng ngoài flag |

Ba cột là các **lớp điều khiển logic**, không nhất thiết là ba hệ thống hoặc ba thời điểm độc lập. Ví dụ, một Rolling Update mặc định trên Kubernetes vừa tạo Pod `v2` vừa khiến các Pod mới nhận traffic khi Ready; do đó triển khai và chuyển lưu lượng **có thể diễn ra cùng lúc**. Tách khái niệm giúp xác định đúng nguyên nhân và biện pháp ứng phó.

## 3. Triển khai phần mềm: đưa bản build vào môi trường chạy

**Deployment** là quá trình đưa phiên bản ứng dụng cùng cấu hình vận hành đến một môi trường để hệ thống có thể thực thi nó. Trong Kubernetes, đối tượng `Deployment` khai báo số replica, image, chiến lược cập nhật và mẫu Pod; controller cố đưa trạng thái thực tế về trạng thái mong muốn.

Một quy trình triển khai thường gồm:

1. Build và kiểm thử artifact; đóng gói image và gắn mã định danh bất biến (ưu tiên image digest).
2. Kiểm tra cấu hình, secret, quyền truy cập và tài nguyên môi trường.
3. Cập nhật manifest hoặc deployment revision.
4. Khởi chạy instance mới; chờ `startupProbe` và `readinessProbe` đạt yêu cầu.
5. Quan sát kết quả rollout và các tín hiệu ứng dụng, đặc biệt sau khi instance mới bắt đầu nhận request.

Triển khai thành công theo controller chưa đủ chứng minh hành vi nghiệp vụ đúng: Pod có thể báo `Ready` nhưng API tính tiền sai, gặp lỗi sau một số request hoặc không tương thích với message trong queue.

### Ví dụ: đưa image mới lên Kubernetes

Giả sử Deployment đã tồn tại, container tên `api`, image `v1` đang chạy; registry và image dưới đây là ví dụ:

```bash
# Cập nhật image ứng dụng.
kubectl set image deployment/checkout-api \
  api=registry.example.com/checkout-api:v2

# Quan sát tiến độ và các Pod.
kubectl rollout status deployment/checkout-api --timeout=5m
kubectl get pods -l app=checkout-api -o wide

# Khi cần quay lại bản Deployment trước đó.
kubectl rollout undo deployment/checkout-api
```

Lệnh `kubectl set image` thay template của Deployment và kích hoạt rollout theo `strategy` đã cấu hình. Với Rolling Update thông thường, Pod mới sẽ được thêm vào EndpointSlice của Service khi đáp ứng readiness; tức là traffic có thể tự chuyển dần trong quá trình deploy. Nếu cần kiểm soát chính xác khi nào `v2` được nhận traffic, đặt `v2` vào một nhóm/backend riêng hoặc dùng cơ chế định tuyến phù hợp.

**Không nhầm lẫn với build hoặc publish image:** image được đẩy lên registry chỉ là artifact sẵn sàng triển khai; nó chưa tự chạy trong cluster.

## 4. Chuyển lưu lượng: kiểm soát request đi đến backend nào

**Traffic shifting** là thay đổi quy tắc định tuyến request giữa các backend đang tồn tại. Các backend có thể chạy hai phiên bản ứng dụng, hai môi trường hoặc hai khu vực. Điểm kiểm soát có thể nằm ở Kubernetes Service, Gateway, Ingress controller, service mesh hoặc cloud load balancer.

Một vài phương thức phổ biến:

- **Chuyển toàn bộ (cutover):** 100% traffic từ Blue sang Green. Thường gặp ở Blue-Green.
- **Chuyển theo trọng số:** 95% request đến Stable, 5% đến Canary; tăng dần khi chỉ số tốt.
- **Chọn theo điều kiện:** định tuyến theo header, cookie, tài khoản, khu vực hoặc nguồn request nếu công cụ hỗ trợ.
- **Định tuyến ổn định theo phiên:** giữ một phiên hoặc nhóm người dùng vào cùng backend khi ứng dụng có trạng thái phiên và cần tính nhất quán.

### Phân biệt “5% request” với “5% người dùng”

Trọng số 5% tại Gateway thường có nghĩa **khoảng 5% request** sẽ đi tới Canary trong điều kiện đủ mẫu; nó **không tự bảo đảm** chỉ 5% người dùng bị tác động. Một người dùng có thể gửi nhiều request đến cả hai backend. Nếu cần chỉ một nhóm người dùng thử nghiệm, phải có khóa cohort ổn định (ví dụ user ID được hash có kiểm soát) hoặc routing theo cookie/phiên và bảo đảm tính nhất quán.

Mặt khác, 5% traffic gửi vào phiên bản mới vẫn có thể làm hỏng dịch vụ ở diện rộng nếu phiên bản đó ghi schema hoặc message không tương thích vào tài nguyên **dùng chung**.

### Ví dụ: dùng Gateway API chia 95%/5% trên Kubernetes

Giả sử đã cấu hình Gateway controller tương thích Gateway API, `Gateway` tên `shop-gateway`, hai Service `checkout-stable` và `checkout-canary` cùng lắng nghe cổng 80, đều có backend đã Ready.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
spec:
  parentRefs:
    - name: shop-gateway
  hostnames:
    - checkout.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
```

Trong quy tắc này, hai trọng số có tổng là 100; Canary nhận **tỷ trọng dự kiến** 5% request khớp route. Trọng số là giá trị **tương đối**, không bắt buộc tổng 100, nhưng dùng tổng 100 giúp đọc dễ hơn. Phải kiểm tra Gateway controller thực tế có hỗ trợ tính năng/phiên bản API tương ứng và điều kiện chấp nhận route. Có thể quan sát bằng:

```bash
kubectl apply -f checkout-route.yaml
kubectl get httproute checkout-route -o yaml
kubectl get endpointslices -l kubernetes.io/service-name=checkout-canary
```

Để dừng Canary, cập nhật trọng số Stable/Canary thành `100/0` hoặc loại backend Canary khỏi route theo quy trình GitOps của môi trường. Việc đổi trọng số tác động lên các request mới sau khi cấu hình đã có hiệu lực; request đang chạy, kết nối dài, cache hoặc sticky session có thể chưa chuyển ngay.

**Điểm cốt lõi:** Gateway có thể đưa request đến `v2` dù các tính năng mới bên trong `v2` vẫn đang tắt. Routing chọn **phiên bản xử lý request**, không tự chọn **hành vi nghiệp vụ** bên trong phiên bản.

## 5. Phát hành tính năng: quyết định ai nhìn thấy hành vi mới

**Feature release** là mở một hành vi/tính năng cho người dùng mục tiêu. Một cách thường dùng là **feature flag**: code mới được đưa sẵn vào ứng dụng, nhưng nhánh hành vi mới chỉ chạy khi flag được bật cho ngữ cảnh phù hợp.

Ví dụ giả mã:

```javascript
function calculatePromotion(order, user, flags) {
  const enabled = flags.isEnabled("new_promotion", {
    userId: user.id,
    tenantId: user.tenantId
  });

  if (enabled) {
    return calculatePromotionV2(order);
  }

  return calculatePromotionV1(order);
}
```

`isEnabled` là API minh họa, không gắn với một SDK cụ thể. Flag có thể bật cho nhân viên nội bộ, một số tenant, một khu vực hoặc một tỷ lệ người dùng ổn định. Cần thiết kế mặc định và hành vi khi hệ thống cấp flag lỗi: ví dụ tính năng nhạy cảm nên mặc định OFF khi thiếu cấu hình, nhưng quyết định fail-open/fail-closed phải dựa trên yêu cầu sản phẩm và bảo mật.

### Bật flag 10% không tương đương route Canary 10%

- **10% feature release:** một tập người dùng/tài khoản được phép dùng nhánh xử lý mới. Họ có thể đang được xử lý bởi cùng một phiên bản ứng dụng như những người khác.
- **10% traffic Canary:** một phần request đi tới backend phiên bản mới. Bên trong backend đó, flag vẫn có thể OFF.
- **Kết hợp cả hai:** nếu chỉ Canary chứa code mới và flag chỉ ON cho cohort, tỷ lệ người **thực sự trải nghiệm** tính năng phụ thuộc vào cả routing, targeting, kiểu phiên, phân bố request và sự chồng lấp giữa hai nhóm; không suy ra chính xác bằng phép nhân hai phần trăm.

Feature flag giúp đội phát triển **deploy trước, release sau** và tắt nhanh hành vi có vấn đề. Tuy nhiên, không phải mọi lỗi đều nằm sau flag: việc khởi tạo ứng dụng, kết nối DB, cấu hình, bảo mật, memory leak hay DB migration có thể tác động tới toàn bộ `v2` ngay cả khi flag OFF.

### Các dạng flag và vòng đời

| Dạng flag | Mục đích | Cách quản lý |
|---|---|---|
| **Release flag** | Mở tính năng mới dần dần | Gắn owner, ngày rà soát và kế hoạch xóa flag sau ổn định |
| **Experiment flag** | So sánh hai biến thể A/B | Phân nhóm ổn định, đo outcome, tránh nhiễu mẫu |
| **Operational kill switch** | Tắt nhanh thành phần rủi ro | Diễn tập quyền tắt, xác minh độ trễ lan truyền |
| **Permission/entitlement** | Quyết định ai có quyền dùng chức năng | Dùng kiểm soát quyền ở server; không coi flag ở client là biện pháp bảo mật |

Các release flag tồn tại vô thời hạn sẽ tạo nợ kỹ thuật do nhiều nhánh cần duy trì và thử nghiệm. Khi phát hành hoàn tất, xóa nhánh cũ, flag tạm và test liên quan theo quy trình thay đổi có kiểm soát.

## 6. Một trục thời gian, ba trạng thái độc lập

Xét cùng tính năng `new_promotion`. Bảng sau mô tả một quy trình hợp lý; các tỷ lệ chỉ minh họa:

| Thời điểm | Trạng thái triển khai | Trạng thái routing | Trạng thái feature flag | Người dùng trải nghiệm gì? |
|---|---|---|---|---|
| T0 | `v1` chạy ổn định | 100% → `v1` | OFF | Hành vi cũ |
| T1 | Đưa `v2` vào backend Canary, đã qua health check | 100% → `v1` | OFF | Hành vi cũ; chưa có request sản xuất đến Canary |
| T2 | `v1` và `v2` cùng chạy | 95% → `v1`, 5% → `v2` | OFF | Request Canary dùng binary mới nhưng tính năng vẫn tắt |
| T3 | Không thay đổi image | Giữ 95%/5% | ON với cohort thử nghiệm | Chỉ request tới backend có code mới **và** thỏa rule flag mới chạy hành vi mới |
| T4 | `v2` đã qua các vòng kiểm chứng | Tăng dần tới 100% → `v2` | ON với tỷ lệ/cohort tăng dần | Tính năng được mở rộng có kiểm soát |
| T5 | `v2` đã ổn định | 100% → `v2` | ON toàn bộ đối tượng đủ điều kiện | Phát hành hoàn tất; lên kế hoạch dọn flag |

### Sơ đồ luồng hoạt động

```mermaid
flowchart TD
  A[CI/CD build và triển khai v2] --> B[Pod v2 sẵn sàng]
  B --> C[Gateway / load balancer chọn backend]
  C --> D[Backend v1]
  C --> E[Backend v2]
  D --> F[Hành vi cũ]
  E --> G{Feature flag bật cho user?}
  G -->|Không| H[Hành vi cũ trong v2]
  G -->|Có| I[Hành vi mới trong v2]
```

Sơ đồ nhấn mạnh hai điểm khác nhau: Gateway chọn **nơi** xử lý request; feature flag chọn **nhánh hành vi** khi request đã vào ứng dụng. Nếu `v1` không chứa code hỗ trợ flag, bật flag không thể làm `v1` tự chạy tính năng mới.

### Ba tình huống dừng khẩn cấp

1. **Bug chỉ ở logic khuyến mãi mới:** tắt `new_promotion`; kiểm tra cohort đã trở lại logic cũ và giao dịch sai đã được phát hiện/xử lý.
2. **`v2` lỗi dù flag OFF, nhưng `v1` vẫn hoạt động:** chuyển routing từ Canary/Green về Stable/Blue; ngừng đưa request mới vào `v2`.
3. **`v2` gây lỗi hạ tầng hoặc dữ liệu chung, cả `v1` cũng bị ảnh hưởng:** cần xử lý nguyên nhân nền tảng, dữ liệu, transaction hoặc dependency; chỉ tắt flag hay đổi route có thể **không đủ**.

## 7. Liên hệ với bốn chiến lược triển khai

**Recreate, Rolling Update, Blue-Green và Canary** là bốn cách tổ chức thay phiên bản/hạ tầng phục vụ; chúng liên quan nhưng không đồng nghĩa với feature release.

| Chiến lược | Deploy diễn ra thế nào? | Traffic thay đổi thế nào? | Feature flag có vai trò gì? |
|---|---|---|---|
| **Recreate** | Dừng instance cũ, khởi chạy phiên bản mới | Có thể có khoảng trống không có backend Ready | Có thể để tính năng OFF khi ứng dụng trở lại, nhưng không giải quyết downtime do Recreate |
| **Rolling Update** | Thay Pod theo đợt, điều chỉnh `maxSurge`/`maxUnavailable` | Service tự gửi request tới Pod mới khi Ready, tỷ trọng thay đổi theo số Pod và tải | Giữ hành vi mới OFF trong lúc hai binary cùng phục vụ; bật sau khi rollout ổn định |
| **Blue-Green** | Dựng Green song song với Blue | Cutover route khi Green sẵn sàng; có thể chuyển ngược | Kiểm tra Green với flag OFF/ON trong phạm vi thử nghiệm rồi release riêng |
| **Canary** | Giữ Stable và Canary đồng thời | Chuyển một phần traffic có chủ đích tới Canary, tăng theo metric | Có thể bật tính năng theo cohort độc lập; cần hiểu giao điểm giữa hai nhóm |

**Đánh đổi:**

- Recreate đơn giản về tài nguyên song có thể cần downtime.
- Rolling thường tiết kiệm hơn việc giữ hai môi trường đầy đủ nhưng đòi hỏi các phiên bản tương thích khi cùng tồn tại.
- Blue-Green cần hai nhóm capacity trong lúc chuyển đổi; đổi route nhanh nhưng nếu cutover 100% thì rủi ro có thể ảnh hưởng toàn bộ lưu lượng.
- Canary giảm phạm vi phơi nhiễm của lỗi chỉ lộ dưới traffic thật, đổi lại phải có routing và telemetry đủ tốt.

Các chiến lược này không phải lựa chọn loại trừ nhau ở mọi tầng. Ví dụ: bên trong nhóm Canary vẫn có thể dùng Rolling Update để thay Pod; sau đó Gateway quyết định 5% hay 25% request được gửi tới nhóm đó. Flag tiếp tục quyết định ai được dùng tính năng mới.

## 8. Health check, quan sát và tiêu chí quyết định

Một triển khai an toàn có ba lớp bằng chứng:

### 8.1. Khả năng khởi chạy và phục vụ

- **Startup probe:** ứng dụng đã hoàn tất khởi động chưa?
- **Readiness probe:** Pod có thể phục vụ request mới không? Readiness thất bại khiến Pod bị loại khỏi tập endpoint sẵn sàng của Service.
- **Liveness probe:** tiến trình bị kẹt đến mức cần restart không? Không dùng liveness để restart toàn bộ Pod mỗi lần DB dao động.

Cần kiểm tra cả **graceful shutdown**: Pod ngừng nhận request mới, xử lý/dừng hợp lý request đang chạy, và đủ thời gian drain kết nối. Các probe chỉ phản ánh điều mà ứng dụng khai báo và được cấu hình; chúng không tự xác nhận tính đúng đắn nghiệp vụ.

### 8.2. Traffic thực sự đi đâu

Khi chuyển route, đo:

- Số request theo `app_version` hoặc `backend`, không chỉ đọc giá trị weight trong manifest.
- Error rate và timeout riêng cho Stable/Canary; p95/p99 latency và tình trạng connection/draining.
- Tỷ lệ request gửi tới bản cũ trong thời gian chuyển dần, bao gồm kết nối dài hoặc session.

Trọng số 95/5 là cấu hình dự kiến; phân bố thực tế có thể lệch do ít request, sticky session hoặc các đặc điểm router.

### 8.3. Tính năng thực sự bật cho ai

Khi bật flag, đo:

- Số người dùng/tài khoản được phân vào variant mới và số người thực sự gọi code path mới.
- Tỷ lệ thành công của nghiệp vụ, ví dụ số đơn hàng hợp lệ, tỷ lệ thanh toán lỗi, khuyến mãi tính sai.
- Metric theo cả `app_version` và `flag_variant` để không nhầm lỗi từ rollout với lỗi từ tính năng.

Nên tránh đưa dữ liệu định danh nhạy cảm vào label metric có cardinality cao; phân tích cohort qua hệ thống sự kiện có quyền truy cập phù hợp khi cần.

### Tiêu chí tăng hoặc dừng (ví dụ thực hành)

```text
Tiếp tục Canary từ 5% lên 25% nếu:
- Backend mới Ready và không có restart bất thường.
- Đã có đủ request trong cửa sổ quan sát để so sánh.
- Error rate và p95 latency không vi phạm ngưỡng đã thống nhất.
- Chỉ số đơn hàng/thanh toán không phát hiện lỗi nghiệp vụ.

Dừng ngay và khôi phục nếu:
- Phát hiện giao dịch sai tiền hoặc sai dữ liệu.
- Tỷ lệ lỗi/tốc độ timeout Canary vượt ngưỡng cho phép.
- Route mất cân bằng bất thường hoặc Stable cũng bị suy giảm.
```

Ngưỡng và thời gian cần dựa trên SLO, lưu lượng thật, tải theo giờ và mức nghiêm trọng của hệ thống. Các con số định sẵn như 5% hoặc “10 phút” chỉ là ví dụ, không phải tiêu chuẩn chung.

## 9. Tương thích dữ liệu là điều kiện để cả ba cách điều khiển có ích

Khi `v1` và `v2` cùng chạy hoặc `v1` được giữ để rollback, chúng thường chia sẻ database, queue, cache và các service phụ thuộc. Điều này tạo ra rủi ro **vượt qua ranh giới của route và flag**.

**Tình huống:** `v2` đổi tên cột DB `promotion_amount` thành `discount_total` và xóa cột cũ ngay khi deploy. `v1` vẫn đọc `promotion_amount` nên lỗi dù 95% traffic còn ở `v1`. Đổi route về `v1` hay tắt feature flag đều không giúp `v1` đọc được schema đã mất.

Cách tổ chức tương thích thường dùng là **Expand → Migrate → Contract**:

1. **Expand:** thêm cột/field mới theo hướng tương thích ngược; giữ dữ liệu cũ cho consumer đang hoạt động.
2. **Migrate:** cho `v2` đọc định dạng cũ/mới, bảo đảm quy tắc ghi phù hợp; chuyển dữ liệu hiện có và đo tiến độ.
3. **Verify:** kiểm thử đường đọc/ghi của `v1` và `v2` khi cùng tồn tại, cả lúc bật/tắt flag và chuyển route ngược; kiểm chứng contract của event/message.
4. **Contract:** chỉ xóa cột/nhánh tương thích cũ sau khi hết nhu cầu rollback và không còn consumer phụ thuộc.

Các side effect không thể tự hoàn tác bao gồm giao dịch ngoài hệ thống, email đã gửi, message không tương thích đã phát và dữ liệu bị tính sai. Với những trường hợp đó, cần kế hoạch sửa hoặc bù giao dịch (compensation), đối soát và khôi phục riêng. Rollback code, routing hay flag chỉ thay đổi **hành vi tương lai**, không xóa lịch sử tác động.

## 10. Rollback đúng lớp để giảm thời gian ảnh hưởng

| Triệu chứng | Thao tác khẩn cấp thường phù hợp | Cần kiểm chứng sau thao tác |
|---|---|---|
| Tính năng mới tính sai nhưng lõi ứng dụng khỏe | Tắt release flag/kill switch | Log cho thấy nhánh mới ngừng chạy; kết quả nghiệp vụ trở về bình thường |
| `v2` tăng 5xx dù flag OFF | Đưa traffic về `v1` hoặc giảm trọng số Canary về 0 | Các request mới đến backend ổn định; kiểm tra request đang chạy |
| Toàn bộ phiên bản mới chưa thể khởi chạy/Ready | Dừng hoặc `kubectl rollout undo` nếu đủ điều kiện | Pod cũ Ready, Service có endpoint khỏe; metric phục hồi |
| Xảy ra lỗi sau Blue-Green cutover | Đổi route về Blue nếu Blue còn khả dụng và dữ liệu tương thích | Phân bố request và health metric xác nhận Blue đã nhận lưu lượng |
| Migration phá schema chung, bản cũ không đọc được | Khôi phục tính tương thích schema/dữ liệu theo runbook | Kiểm tra toàn bộ client, worker, API và tính đúng đắn dữ liệu |

**Lưu ý về “nhanh”:** flag có thể được cache hoặc cập nhật không đồng bộ; router cần thời gian nhận cấu hình mới; Pod cần thời gian khởi động lại. Vì vậy phải đo **thời gian hiệu lực thực tế** và mức tác động sau rollback, không chỉ thời gian trả về của lệnh điều khiển.

Một runbook tối thiểu cần có: người quyết định, điều kiện kích hoạt, cách đặt flag OFF, cách chuyển route về Stable, cách rollback image, các giới hạn dữ liệu, dashboard quan sát, quy tắc thông báo sự cố và xác nhận phục hồi.

## 11. Bài thực hành: deploy trước, định tuyến sau, release cuối cùng

**Bối cảnh:** nhóm phát triển bổ sung `new_promotion` vào `checkout-api:v2`; `checkout-api:v1` đang phục vụ. Mục tiêu là chứng minh ba thao tác riêng biệt và hai cách dừng tương ứng.

**Điều kiện chuẩn bị:** cluster hoặc nền tảng cloud hỗ trợ hai backend và route có trọng số; một cách quản lý feature flag; image dùng được cho `v1` và `v2`; dashboard phân biệt `app_version` và `flag_variant`; dữ liệu thử nghiệm. Giả sử `v1` không hỗ trợ tính năng mới, `v2` có code cũ và mới sau flag.

1. **Thiết lập baseline:** chạy `v1`, route 100% về Stable, flag OFF. Ghi số request/phiên bản, error rate, p95 latency và tỷ lệ nghiệp vụ thành công.
2. **Triển khai riêng `v2`:** tạo Deployment/Service Canary mới; kiểm tra `/ready` và smoke test trực tiếp vào Canary, chưa sửa route sản xuất. Chứng minh ứng dụng `v2` đã chạy nhưng chưa có request thông thường từ người dùng.
3. **Chuyển 5% traffic:** cập nhật Gateway/Ingress/load balancer từ `100/0` thành `95/5`; giữ flag OFF. Đo request theo backend và xác minh người dùng vẫn nhận hành vi khuyến mãi cũ ở cả hai phiên bản.
4. **Phát hành tính năng có giới hạn:** bật flag cho một tài khoản hoặc nhóm thử nghiệm xác định; gửi request của nhóm này qua backend có `v2`; xác nhận chỉ nhóm được bật mới dùng logic khuyến mãi mới. Lưu ý nếu route ngẫu nhiên 95/5, một user có thể chạm cả `v1` và `v2`; muốn kiểm thử nhất quán nên route cố định cohort hoặc gọi trực tiếp backend Canary trong giai đoạn kiểm chứng.
5. **Tạo lỗi có kiểm soát ở nhánh mới:** mô phỏng tính sai trên dữ liệu thử nghiệm; tắt flag, quan sát thời gian hiệu lực và xác minh nhánh cũ hoạt động dù Canary vẫn đang có traffic.
6. **Mô phỏng lỗi chung của `v2`:** với flag OFF, tạo lỗi chỉ ở `v2`; chuyển trọng số về `100/0`, xác nhận request mới về Stable và hồi phục theo metric. Đối chiếu tốc độ phản hồi của traffic rollback với flag rollback.
7. **Kiểm thử dữ liệu:** thêm field theo Expand–Migrate–Contract, chạy song song hai phiên bản; không xóa trường cũ cho đến khi đã hết nhu cầu quay lại. Xác minh rollback route không làm `v1` lỗi schema.
8. **Mở rộng và hoàn tất:** khi hai lớp metric kỹ thuật/nghiệp vụ đạt ngưỡng, mới tăng traffic và cohort. Đánh dấu kế hoạch loại bỏ flag tạm sau khi tính năng ổn định.

### Mẫu ghi nhận kết quả

| Phép thử | Kết quả dự kiến | Bằng chứng cần lưu |
|---|---|---|
| Deploy `v2` khi route 100% `v1` | `v2` chạy/Ready, người dùng vẫn vào `v1` | `kubectl get pods`, response version, metric request |
| Route 5% Canary, flag OFF | Một phần request qua `v2` nhưng chưa bật nhánh mới | Request theo backend, log flag_variant |
| Bật flag cho nhóm thử nghiệm | Chỉ cohort thỏa điều kiện và đến backend `v2` nhận hành vi mới | Test case theo user/cohort, business metric |
| Tắt flag | Hành vi mới ngừng theo độ trễ cập nhật flag | Lịch sử flag change, log nhánh cũ/mới |
| Chuyển route về Stable | Request mới giảm về 0 ở Canary sau khi route có hiệu lực | Gateway status, metric request theo backend |
| Quay lại `v1` sau migration tương thích | Ứng dụng cũ vẫn đọc và ghi dữ liệu hợp lệ | Kiểm thử DB/API, log lỗi schema |

### Câu hỏi tự kiểm tra

1. **Một image mới đã được đẩy lên registry. Đây có phải deployment thành công không?**  
   *Chưa; image mới là artifact. Deployment đòi hỏi phiên bản đã được đưa vào môi trường và thực thi theo trạng thái mong muốn.*

2. **Một Deployment `v2` có tất cả Pod Ready. Người dùng đã thấy tính năng mới chưa?**  
   *Chưa chắc. Request có thể chưa được route vào `v2`; ngay cả khi đã vào, feature flag có thể vẫn OFF.*

3. **Tại sao Canary routing 5% và flag targeting 5% không cùng một ý nghĩa?**  
   *Routing chia request/backend; targeting chia quyền tiếp cận hành vi theo nhóm người dùng hoặc điều kiện.*

4. **Vì sao tắt flag không thay thế được rollback image?**  
   *Vì flag chỉ bao phủ những code path được đặt dưới điều kiện, không bảo đảm an toàn cho startup, cấu hình, dependency, tài nguyên, schema hoặc logic nền tảng.*

5. **Vì sao rollback route về Blue có thể vẫn thất bại?**  
   *Vì Blue có thể không tương thích với dữ liệu do Green ghi, hoặc tài nguyên chung đã bị tác động.*

## 12. Những nguyên tắc cần mang sang môi trường thực tế

- Đặt tên rõ ràng cho **deployment version**, **routing target** và **feature variant** trong dashboard và lịch sử thay đổi.
- Kiểm chứng hệ thống hoạt động đúng cả lúc flag OFF, kể cả khi **hai phiên bản đang chạy song song**.
- Phân biệt traffic theo request với targeting theo người dùng; dùng cơ chế phân nhóm ổn định khi nghiệp vụ yêu cầu.
- Không tăng tỷ lệ Canary hoặc cohort chỉ vì Pod Ready; cần metric kỹ thuật và nghiệp vụ đáng tin, so với baseline.
- Chuẩn bị điểm quay lại ở cả ba lớp: image/revision, route/weight và flag/rule; kiểm thử khả năng rollback với schema dữ liệu thực tế.
- Dọn release flag tạm sau khi phát hành hoàn tất và an toàn; tránh tích lũy nhánh code cũ lâu dài.

**Kết luận:** triển khai phần mềm quyết định **phiên bản nào đang chạy**, chuyển lưu lượng quyết định **request đến phiên bản nào**, còn phát hành tính năng quyết định **ai được dùng hành vi mới**. Khi phân biệt đúng ba lớp, đội DevOps có thể kết hợp Rolling Update, Blue-Green và Canary với feature flag để kiểm soát downtime, tài nguyên, phạm vi rủi ro, quan sát tác động và rollback phù hợp trên Kubernetes hoặc cloud.

