# Phân biệt tỷ lệ số instance với tỷ lệ lưu lượng thực tế

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, Canary là chiến lược đưa phiên bản mới đến một phần nhỏ lưu lượng trước khi mở rộng cho toàn bộ người dùng. Khi cấu hình Canary, nhóm thường nhìn thấy hai con số: số instance hoặc Pod chạy phiên bản mới, và tỷ lệ traffic được gửi đến phiên bản mới. Hai con số này có liên quan nhưng không đồng nghĩa.

Ví dụ, nếu có hai Pod canary và tám Pod stable, tỷ lệ instance canary là 20%. Điều đó không bảo đảm đúng 20% request thực tế đi đến canary. Mỗi Pod có thể xử lý lượng request khác nhau; kết nối có thể được giữ lâu; session có thể được ghim vào một backend; và cơ chế phân phối của Service, ingress hoặc service mesh có thể chọn backend ở các cấp khác nhau. Muốn giới hạn rủi ro phát hành theo tỷ lệ người dùng hoặc request, cần hiểu rõ cơ chế định tuyến và đo tỷ lệ thực tế tại đúng tầng cần kiểm soát.

Bài học này giúp người học phân biệt tỷ lệ instance, tỷ lệ kết nối, tỷ lệ request và tỷ lệ byte; tính được tỷ lệ kỳ vọng trong các điều kiện khác nhau; nhận diện các yếu tố làm sai lệch phân phối; cấu hình weighted routing trên Kubernetes hoặc cloud; và kiểm chứng Canary bằng metric thay vì chỉ nhìn số Pod.

Trong bốn chiến lược của module, Recreate thay thế phiên bản theo kiểu dừng rồi tạo lại, Rolling Update thay từng nhóm instance, Blue-Green chuyển traffic giữa hai môi trường, còn Canary giới hạn mức tiếp xúc với phiên bản mới theo một phần lưu lượng hoặc nhóm người dùng. Với Canary, việc hiểu tỷ lệ instance khác tỷ lệ traffic là điều kiện để kiểm soát đúng mức rủi ro, downtime và tài nguyên khi tăng dần phạm vi phát hành.

## 1. Bốn tỷ lệ khác nhau cần phân biệt

Khi nói “10% Canary”, trước hết phải xác định 10% của đại lượng nào. Các chỉ số sau không thể thay thế cho nhau:

| Đại lượng | Cách tính | Trả lời câu hỏi |
|---|---|---|
| Tỷ lệ instance | Số instance canary / tổng instance | Bao nhiêu Pod hoặc VM chạy phiên bản mới? |
| Tỷ lệ kết nối | Số kết nối được gán cho canary / tổng kết nối | Bao nhiêu kết nối được thiết lập đến phiên bản mới? |
| Tỷ lệ request | Số request đến canary / tổng request | Bao nhiêu request được xử lý bởi phiên bản mới? |
| Tỷ lệ byte | Số byte vào/ra qua canary / tổng byte | Bao nhiêu dữ liệu mạng đi qua phiên bản mới? |

Ví dụ, hai Pod canary có thể chỉ chiếm 20% tổng số Pod nhưng nhận 45% request nếu mỗi Pod canary xử lý nhiều request hơn Pod stable. Ngược lại, hai Pod canary có thể chỉ nhận 5% request nếu tải của chúng thấp hơn nhiều. Tỷ lệ byte còn có thể khác tỷ lệ request: một số ít request tải file lớn có thể chiếm phần lớn băng thông.

Vì vậy, khi viết kế hoạch phát hành, không nên ghi đơn giản “canary 10%” nếu chưa định nghĩa đó là 10% số Pod, số kết nối mới, request, người dùng hay byte. Với mục tiêu giới hạn tác động đến người dùng, tỷ lệ request hoặc tỷ lệ người dùng thường hữu ích hơn tỷ lệ instance; với mục tiêu bảo vệ băng thông, cần theo dõi thêm byte và throughput.

## 2. Tỷ lệ instance chỉ phản ánh cách bố trí năng lực

Tỷ lệ instance được tính bằng:

\[
R_{instance}=\frac{N_{canary}}{N_{stable}+N_{canary}}\times 100\%
\]

Trong đó `N_canary` là số Pod hoặc instance chạy phiên bản mới, còn `N_stable` là số instance chạy phiên bản ổn định.

Ví dụ có hai Pod canary và tám Pod stable:

\[
R_{instance}=\frac{2}{2+8}\times 100\%=20\%
\]

Con số 20% nói rằng một phần năm số instance đang chạy phiên bản mới. Nó hữu ích để ước lượng tài nguyên, số replica, sức chứa và cách phân bổ workload. Nhưng nó không cho biết chính xác request được phân phối ra sao.

Tỷ lệ instance chỉ gần với tỷ lệ request khi nhiều điều kiện cùng đúng: các Pod có năng lực tương đương, tải được phân phối khá đều, mỗi Pod có số request trên một đơn vị thời gian tương đương, không có session affinity đáng kể, và cơ chế định tuyến chọn backend đủ độc lập giữa các request. Trong hệ thống thực tế, những giả định này thường không hoàn toàn đúng.

## 3. Tỷ lệ request phụ thuộc vào tải trên từng instance

Nếu mỗi Pod xử lý số request khác nhau, tỷ lệ request không còn bằng tỷ lệ Pod. Có thể ước lượng theo thông lượng từng nhóm:

\[
R_{request}=\frac{N_{canary}\times \lambda_{canary}}
{N_{canary}\times \lambda_{canary}+N_{stable}\times \lambda_{stable}}\times 100\%
\]

Trong đó `λ` là số request trung bình mỗi instance xử lý trong cùng một khoảng thời gian. Công thức giả định các instance trong mỗi nhóm có thông lượng tương đương; khi tải từng Pod khác nhau nhiều, nên cộng số request đo được của từng Pod thay vì dùng trung bình.

**Ví dụ 1 — số Pod canary thấp nhưng request share cao.** Có tám Pod stable, mỗi Pod xử lý 100 request/giây; hai Pod canary, mỗi Pod xử lý 300 request/giây.

- Stable: \(8\times100=800\) request/giây.
- Canary: \(2\times300=600\) request/giây.
- Tổng: 1.400 request/giây.
- Tỷ lệ request canary: \(600/1.400\approx42,9\%\).

Tỷ lệ instance chỉ là 20%, nhưng tỷ lệ request thực tế theo ví dụ là khoảng 42,9%. Nếu nhóm cho rằng “hai trên mười Pod nghĩa là 20% traffic”, nhóm sẽ đánh giá thấp mức tiếp xúc của người dùng với phiên bản mới.

**Ví dụ 2 — tỷ lệ instance cao hơn tỷ lệ request.** Có tám Pod stable, mỗi Pod xử lý 100 request/giây; hai Pod canary chỉ xử lý 20 request/giây.

- Stable: 800 request/giây.
- Canary: 40 request/giây.
- Tỷ lệ request canary: \(40/840\approx4,8\%\).

Trong trường hợp này, 20% instance chỉ nhận khoảng 4,8% request. Nguyên nhân có thể là canary nhận ít kết nối, tải chưa đều, Pod đang warm-up hoặc một số request bị từ chối/timeout trước khi được ghi nhận thành công.

Các ví dụ trên cho thấy tỷ lệ replica không phải công cụ kiểm soát chính xác phạm vi người dùng. Nó chủ yếu mô tả năng lực đã triển khai; routing và telemetry mới cho biết traffic đang đi đâu.

## 4. Cơ chế phân phối backend ảnh hưởng tỷ lệ ra sao?

### 4.1. Kubernetes Service và EndpointSlice

Kubernetes Service chọn Pod thông qua label selector. EndpointSlice lưu thông tin các endpoint tương ứng. Khi stable và canary cùng được chọn bởi một Service, dataplane trong cluster phân phối kết nối đến các endpoint đủ điều kiện phục vụ.

Service tiêu chuẩn không có trường cấu hình trọng số request kiểu `stable: 90`, `canary: 10`. Nếu gom hai nhóm Pod vào cùng selector, nhóm có nhiều endpoint hơn thường có xác suất được chọn cao hơn ở tầng kết nối/backend, nhưng đây không phải cam kết rằng cùng tỷ lệ đó sẽ đúng với số HTTP request hoặc số người dùng.

Ví dụ cấu hình Service chọn chung hai nhóm:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
spec:
  selector:
    app: checkout
  ports:
    - port: 80
      targetPort: 8080
```

Nếu Pod stable và canary đều có `app: checkout`, cả hai nhóm có thể trở thành endpoint. Khi đó, số endpoint là một yếu tố ảnh hưởng phân phối kết nối. Nhưng nếu một kết nối HTTP keep-alive gửi hàng trăm request, tất cả request trên kết nối đó có thể tiếp tục đến cùng backend. Do đó, tỷ lệ request có thể khác tỷ lệ endpoint.

Muốn đo đúng, hãy kiểm tra endpoint thực tế và metric request gắn nhãn phiên bản. Đừng suy ra tỷ lệ traffic từ số Pod hoặc từ số endpoint một cách máy móc.

### 4.2. Định tuyến tầng L4 và L7

Sự khác nhau giữa L4 và L7 rất quan trọng:

- **L4 (transport):** bộ cân bằng thường chọn backend dựa trên flow hoặc kết nối TCP/UDP. Khi kết nối đã được gán cho backend, nhiều request HTTP trên cùng kết nối có thể tiếp tục đến backend đó.
- **L7 (application):** proxy hiểu HTTP hoặc giao thức ứng dụng và có thể chọn backend theo từng request, route, header, cookie hoặc trọng số. Cách thực thi vẫn phụ thuộc connection pool, retry và tính năng của sản phẩm.

Weighted routing ở L7 thường phù hợp hơn khi muốn phân phối theo tỷ lệ request. Tuy vậy, cần xác minh thuật toán của ingress controller hoặc service mesh đang dùng: một số chính sách chọn backend theo request, một số có sticky session, và một số áp dụng trọng số ở tầng upstream connection. Đọc tài liệu của implementation đang triển khai và đo thực tế trước khi dựa vào con số cấu hình.

### 4.3. Weighted routing

Với weighted routing, nhóm đặt trọng số cho từng backend. Ví dụ stable có weight 90 và canary có weight 10. Tổng trọng số là 100, tỷ lệ lựa chọn kỳ vọng của canary là 10% trong điều kiện định tuyến hoạt động theo trọng số và có đủ số lượng request.

Ví dụ dùng Kubernetes Gateway API `HTTPRoute`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout
spec:
  parentRefs:
    - name: public-gateway
  rules:
    - backendRefs:
        - name: checkout-stable
          port: 80
          weight: 90
        - name: checkout-canary
          port: 80
          weight: 10
```

Hai Service `checkout-stable` và `checkout-canary` trỏ đến các nhóm Pod riêng. Gateway nhận request và chọn backend theo trọng số. Khả năng và cách áp dụng chính xác phụ thuộc Gateway implementation; cần kiểm tra controller hỗ trợ phiên bản Gateway API, trạng thái route và hành vi thực tế.

Trọng số 90/10 là xác suất hoặc tỷ lệ phân phối kỳ vọng theo cơ chế định tuyến, không phải cam kết rằng trong mọi cửa sổ một phút sẽ có đúng 90% và 10% request. Với ít request, biến động ngẫu nhiên lớn; với session affinity hoặc connection reuse, số liệu quan sát có thể lệch thêm.

## 5. Vì sao tỷ lệ cấu hình và tỷ lệ thực tế bị lệch?

Có nhiều yếu tố làm tỷ lệ request hoặc người dùng khác với tỷ lệ instance hay trọng số đã đặt:

| Yếu tố | Ảnh hưởng | Cách kiểm tra hoặc giảm sai lệch |
|---|---|---|
| Tải không đều giữa Pod | Một số Pod nhận hoặc xử lý nhiều request hơn | Đo request/giây, concurrency và latency theo Pod/phiên bản |
| Keep-alive / connection pooling | Nhiều request dùng lại một kết nối và tiếp tục đến cùng backend | Theo dõi cả kết nối mới lẫn request; kiểm tra timeout và pool |
| Sticky session / session affinity | Một người dùng hoặc session bị ghim vào một phiên bản | Đo theo user/session; xác định phạm vi cookie hoặc affinity timeout |
| Request dài hoặc streaming | Một kết nối có thể giữ tài nguyên lâu và tạo tải không cân xứng | Đo active connection, thời lượng request, stream và byte |
| Retry | Một request logic có thể tạo nhiều upstream attempt; retry có thể chuyển sang backend khác | Phân biệt logical request với upstream attempt và retry count |
| Timeout / lỗi sớm | Request thất bại có thể không được tính giống nhau ở client, proxy và server | So sánh metric ở ingress, ứng dụng và client; thống nhất mẫu số |
| Autoscaling | Số Pod stable/canary thay đổi theo tải | Ghi nhận replica theo thời gian và không dùng một ảnh chụp để kết luận |
| Readiness và rollout | Pod chưa Ready không nhận traffic; endpoint thay đổi trong cửa sổ quan sát | Theo dõi EndpointSlice và thời điểm Pod Available |
| Locality / zone routing | Traffic có thể ưu tiên endpoint cùng zone hoặc node | Phân tích theo zone, topology và policy locality |
| Traffic không đồng nhất | Một nhóm người dùng tạo nhiều request hoặc tải lớn hơn nhóm khác | Phân tích theo user cohort, route và loại nghiệp vụ |

Một ví dụ phổ biến là sticky session. Nếu 10% session được gán vào canary, tỷ lệ request có thể lớn hơn 10% khi nhóm session đó hoạt động thường xuyên hơn; hoặc nhỏ hơn 10% nếu họ ít hoạt động. Tỷ lệ user, tỷ lệ session và tỷ lệ request là ba đại lượng riêng.

Retry cũng cần được hiểu đúng. Một request của người dùng có thể thất bại ở canary rồi được proxy retry sang stable. Nếu dashboard chỉ đếm request thành công tại backend, tỷ lệ canary có thể thấp; nếu đếm upstream attempts, tỷ lệ canary có thể cao hơn do request retry. Cần xác định rõ mục tiêu đo là request logic, attempt, request thành công hay tổng lưu lượng.

## 6. Chọn mẫu số đúng cho mục tiêu Canary

Không có một tỷ lệ duy nhất phù hợp với mọi câu hỏi. Hãy chọn chỉ số dựa trên điều cần kiểm soát:

| Mục tiêu | Tỷ lệ nên theo dõi | Vì sao |
|---|---|---|
| Giới hạn số người dùng tiếp xúc với phiên bản mới | Tỷ lệ user hoặc session được gán canary | Một user có thể gửi nhiều request; tỷ lệ request không trực tiếp cho biết số người bị ảnh hưởng |
| Giới hạn request đi qua phiên bản mới | Tỷ lệ logical request theo backend/version | Phản ánh phần request ứng dụng xử lý bằng mã mới |
| Kiểm soát kết nối đến backend | Tỷ lệ kết nối mới và active connection | Hữu ích với giao thức giữ kết nối lâu hoặc workload streaming |
| Bảo vệ băng thông | Tỷ lệ byte vào/ra | Một số request lớn có thể chiếm nhiều tài nguyên mạng |
| Bảo vệ năng lực xử lý | Request/giây, concurrency, CPU, memory và queue lag | Cho biết tải và sức ép thực tế trên canary |
| Đánh giá chất lượng bản phát hành | Error rate, latency và chỉ số nghiệp vụ theo phiên bản | Cho biết canary có gây suy giảm chất lượng hay không |

Ví dụ, nếu mục tiêu là thử nghiệm tính năng với tối đa 5% người dùng, nên gán cohort ổn định theo user ID hoặc session ID, rồi đo tỷ lệ user duy nhất thực sự nhận phiên bản mới. Nếu mục tiêu là kiểm tra năng lực xử lý request, hãy đo request/giây và concurrency theo backend. Đặt trọng số 5% ở load balancer không nhất thiết giới hạn 5% người dùng duy nhất, vì một người có thể tạo nhiều kết nối hoặc đổi session.

## 7. Đo lường và xác minh tỷ lệ thực tế

Một quy trình đo đáng tin cậy cần có định danh phiên bản và điểm đo thống nhất.

### 7.1. Gắn nhãn phiên bản

Mỗi response hoặc metric nên có nhãn như `service`, `version`, `environment`, `route` và `zone`. Tránh dùng giá trị có cardinality quá cao như user ID làm label trong hệ thống metrics tổng hợp; có thể dùng log hoặc trace để phân tích cohort cụ thể.

Ví dụ metric ứng dụng có thể phân biệt số request theo phiên bản:

```text
http_requests_total{service="checkout",version="stable",status="200"} 92000
http_requests_total{service="checkout",version="canary",status="200"} 8000
```

Nếu chỉ xét hai nhóm response thành công trong cùng khoảng thời gian, canary chiếm 8% trong tổng 100.000 request thành công. Nhưng nếu có request lỗi, retry hoặc request bị hủy, cần đưa các loại đó vào phép đo phù hợp với mục tiêu. Ví dụ này không đại diện cho mọi request logic nếu metric chỉ tăng khi response thành công.

### 7.2. Tính tỷ lệ quan sát

Với metric đếm request theo phiên bản trong cùng cửa sổ thời gian:

\[
R_{canary}=\frac{Requests_{canary}}
{Requests_{canary}+Requests_{stable}}\times100\%
\]

Giả sử trong năm phút có 8.000 request đến canary và 92.000 request đến stable:

\[
R_{canary}=\frac{8.000}{8.000+92.000}\times100\%=8\%
\]

Nếu cấu hình weighted routing là 90/10 nhưng quan sát chỉ có 8%, cần kiểm tra số request đủ lớn chưa, session affinity, connection reuse, route khác có đi qua cùng metric không, và mẫu số có bỏ qua lỗi hay retry không. Không nên lập tức kết luận controller sai chỉ từ một cửa sổ ngắn.

### 7.3. So sánh ở nhiều điểm đo

Nên đối chiếu ít nhất:

1. **Gateway/Ingress:** request được định tuyến đến backend nào, trọng số và retry ra sao.
2. **Ứng dụng:** request thực sự được xử lý bởi version nào, trả status gì và mất bao lâu.
3. **Client hoặc tầng nghiệp vụ:** request logic thành công hay thất bại, user/session nào bị ảnh hưởng.

Nếu số liệu ba tầng khác nhau, hãy kiểm tra retry, timeout, request bị hủy, cache, route nội bộ và cách đặt tên metric. Một dashboard duy nhất có thể không đủ để mô tả toàn bộ hành trình request.

## 8. Quy trình tăng tỷ lệ Canary

Một tiến trình minh họa có thể bắt đầu ở 1%, sau đó tăng 5%, 10%, 25%, 50% và 100%. Đây là các mốc ví dụ, không phải chuẩn bắt buộc. Mỗi bước cần có thời gian quan sát đủ để thu thập mẫu phù hợp và kiểm tra các chỉ số quan trọng.

Trước khi tăng tỷ lệ:

- Xác minh tỷ lệ request hoặc user thực tế gần với mục tiêu đã định.
- Đảm bảo số lượng mẫu đủ lớn để đánh giá; 10 request không đủ để kết luận tỷ lệ lỗi 1%.
- So sánh error rate, latency p95/p99, saturation và chỉ số nghiệp vụ giữa canary và stable.
- Kiểm tra canary không bị quá tải dù chỉ chiếm tỷ lệ request nhỏ.
- Xác nhận dữ liệu, message và side effect vẫn tương thích với stable trong thời gian hai phiên bản cùng chạy.

Nếu một chỉ số vượt ngưỡng, dừng tăng tỷ lệ, đưa traffic về stable theo runbook và điều tra. Với lỗi nghiêm trọng như sai lệch dữ liệu, lộ dữ liệu hoặc giao dịch sai, không cần chờ hết cửa sổ quan sát mới dừng.

```mermaid
flowchart TD
    A[Deploy canary với tỷ lệ nhỏ] --> B[Đo instance, request, user và byte]
    B --> C{Tỷ lệ thực tế đúng mục tiêu?}
    C -- Chưa --> D[Kiểm tra routing, affinity, retry và metric]
    D --> B
    C -- Rồi --> E[So sánh lỗi, latency và nghiệp vụ]
    E --> F{Đạt ngưỡng?}
    F -- Không --> G[Ngừng tăng tỷ lệ, chuyển traffic về stable]
    F -- Có --> H[Tăng tỷ lệ theo checkpoint]
    H --> B
```

## 9. Ví dụ thực hành: hai Pod canary không đồng nghĩa 20% request

Giả sử dịch vụ `checkout` có tám Pod stable và hai Pod canary. Service chọn chung cả mười Pod. Người vận hành thấy tỷ lệ instance canary là 20% và dự đoán tỷ lệ request cũng là 20%.

Sau khi triển khai, metric trong năm phút cho thấy:

| Chỉ số | Stable | Canary | Tổng |
|---|---:|---:|---:|
| Số Pod | 8 | 2 | 10 |
| Tỷ lệ Pod | 80% | 20% | 100% |
| Request thành công | 72.000 | 28.000 | 100.000 |
| Tỷ lệ request thành công | 72% | 28% | 100% |

Canary chỉ chiếm 20% instance nhưng nhận 28% request thành công. Nhóm cần kiểm tra liệu Pod canary có năng lực xử lý cao hơn, stable có nhiều kết nối keep-alive lâu, hoặc phân phối endpoint có bị ảnh hưởng bởi session affinity hay không. Nếu canary nhận tải cao ngoài dự kiến, nó có thể quá tải và kết quả kiểm thử sẽ không phản ánh mức 20% đã dự tính.

Nhóm chuyển sang hai Service riêng và cấu hình weighted routing 90/10 tại Gateway. Sau khi đủ mẫu, metric gateway ghi nhận 10,1% request được gửi đến canary; ứng dụng ghi nhận 9,8% request đã xử lý tại canary. Sai khác nhỏ có thể đến từ retry, timeout hoặc request bị hủy. Nhóm cần kiểm tra định nghĩa metric và chấp nhận sai số trong giới hạn đã đặt trước.

Nếu yêu cầu thực sự là tối đa 10% người dùng tiếp xúc với phiên bản mới, nhóm còn phải gán cohort ổn định theo user/session và đo số người dùng duy nhất. Weighted request routing 90/10 không đảm bảo đúng 10% user duy nhất.

## 10. Checklist trước khi tuyên bố “Canary 10%”

- [ ] Đã nói rõ 10% là tỷ lệ instance, connection, request, user/session hay byte.
- [ ] Đã xác định điểm định tuyến: Service, L4 load balancer, ingress, Gateway API hay service mesh.
- [ ] Đã xác minh trọng số được áp dụng theo connection hay request và có hỗ trợ sticky session không.
- [ ] Stable và canary có Service/backend riêng nếu cần weighted routing rõ ràng.
- [ ] Metric phân biệt phiên bản và dùng cùng cửa sổ thời gian, mẫu số nhất quán.
- [ ] Có thể phân biệt logical request, upstream attempt, retry, lỗi và request thành công.
- [ ] Đã đo tỷ lệ thực tế tại gateway và ứng dụng; tỷ lệ user được đo riêng nếu mục tiêu là giới hạn người dùng.
- [ ] Đã kiểm tra tải không đều, connection reuse, request dài, locality và autoscaling.
- [ ] Có đủ mẫu và thời gian quan sát trước khi tăng tỷ lệ.
- [ ] Có ngưỡng dừng, hành động chuyển về stable và người chịu trách nhiệm rollback.

Tỷ lệ instance cho biết nhóm đã triển khai bao nhiêu năng lực cho phiên bản mới. Tỷ lệ traffic cho biết hệ thống thực sự đưa bao nhiêu request, kết nối hoặc dữ liệu đến phiên bản đó. Canary an toàn đòi hỏi định nghĩa đúng đại lượng cần giới hạn, điều khiển ở đúng tầng định tuyến và xác minh bằng số liệu thực tế trước mỗi lần tăng tỷ lệ.
