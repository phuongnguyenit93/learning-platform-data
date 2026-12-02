# Xác định đơn vị triển khai và danh tính bất biến của artifact

## 1. Vì sao phải xác định đúng artifact trước khi triển khai?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary để chọn cách đưa phiên bản mới tới người dùng theo yêu cầu downtime, tài nguyên và mức rủi ro. Mọi chiến lược đều dựa trên một câu hỏi nền tảng: **chính xác phiên bản nào đang được triển khai và phiên bản nào có thể khôi phục?**

Một lệnh triển khai thành công chưa đủ chứng minh hệ thống đang chạy đúng bản đã kiểm thử. Nếu pipeline kiểm thử image `catalog:1.4.2`, nhưng tag đó bị đẩy lại bằng nội dung khác trước khi production kéo image, nhóm vận hành có thể phát hành một artifact chưa từng được kiểm chứng. Nếu rollback chỉ lưu tên tag `stable`, tag có thể đã trỏ sang nội dung mới và không còn đại diện cho bản cũ.

Vì vậy, trước khi chọn chiến lược triển khai, cần xác định ba thứ:

1. **Đơn vị triển khai:** thành phần nhỏ nhất có thể được phát hành và vận hành như một đơn vị độc lập.
2. **Danh tính artifact:** dấu hiệu xác định chính xác nội dung đã được build và kiểm thử.
3. **Bản ghi phát hành:** thông tin nối artifact với mã nguồn, cấu hình, môi trường, lần triển khai và phương án rollback.

Mục tiêu là bảo đảm artifact được kiểm thử chính là artifact được đưa qua staging và production; khi cần rollback, nhóm có thể gọi lại đúng nội dung đã chạy trước đó. Điều này giúp các thao tác chuyển lưu lượng, kiểm tra sức khỏe và quan sát bản phát hành có ý nghĩa rõ ràng.

## 2. Phân biệt mã nguồn, artifact, cấu hình và release

Các khái niệm này liên quan với nhau nhưng không thể dùng thay thế cho nhau.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Mã nguồn | Nội dung mà nhóm phát triển duy trì và thay đổi | Repository Git, commit `a1b2c3d` |
| Artifact | Đầu ra đã được build, đóng gói và có thể đưa vào môi trường chạy | OCI container image, gói `.jar`, file triển khai function, VM image, bundle frontend |
| Cấu hình triển khai | Thông tin điều chỉnh cách artifact chạy trong một môi trường | Biến môi trường, ConfigMap, Secret, số replica, giới hạn CPU/RAM, địa chỉ dịch vụ phụ thuộc |
| Đơn vị triển khai | Thành phần được phát hành, mở rộng, giám sát và phục hồi theo một vòng đời xác định | Dịch vụ `catalog` với image, cấu hình và tài nguyên Kubernetes của nó |
| Release | Một lần đưa artifact cùng cấu hình và thay đổi liên quan vào sử dụng | `catalog` phiên bản 1.4.2 được triển khai production lúc 10:30 |

Ví dụ, một dịch vụ Kubernetes có thể được đóng gói thành container image. `Deployment` mô tả trạng thái mong muốn của các Pod, còn `Service` cung cấp một địa chỉ truy cập ổn định. Image chứa chương trình và các thành phần runtime cần thiết; manifest, ConfigMap và Secret xác định cách chương trình được chạy trong từng môi trường.

Không nên nhúng cấu hình riêng của production hoặc thông tin bí mật vào image. Cùng một image nên có thể chạy ở môi trường thử nghiệm, staging và production bằng cấu hình tương ứng. Secret cần được quản lý bằng cơ chế phù hợp của nền tảng và quyền truy cập phải được giới hạn.

### 2.1. Chọn đơn vị triển khai theo ranh giới vận hành

Một đơn vị triển khai tốt có ranh giới đủ rõ để nhóm có thể:

- Xác định phiên bản đang chạy và người chịu trách nhiệm.
- Phát hành hoặc khôi phục mà không buộc phải triển khai lại các thành phần không liên quan.
- Đo sức khỏe, lỗi, độ trễ và mức sử dụng tài nguyên riêng.
- Xác định hợp đồng API, dữ liệu và phụ thuộc cần tương thích khi hai phiên bản cùng tồn tại.
- Chọn chiến lược phù hợp với mức quan trọng và khả năng phục vụ của thành phần.

Với kiến trúc microservice, một dịch vụ thường là một đơn vị triển khai độc lập nếu nó có pipeline, cấu hình, giám sát và vòng đời phát hành riêng. Với ứng dụng nguyên khối, cả ứng dụng có thể là một đơn vị. Một frontend tĩnh, một worker xử lý hàng đợi hoặc một function cũng có thể có vòng đời phát hành riêng.

Không nên mặc định một repository tương ứng với một đơn vị triển khai. Một monorepo có thể tạo ra nhiều artifact cho nhiều dịch vụ; ngược lại, một dịch vụ có thể cần image ứng dụng cùng một gói cấu hình hoặc chart triển khai. Hãy dựa vào ranh giới phát hành và vận hành thực tế.

### 2.2. Artifact không bao gồm mọi thứ của một release

Một release có thể gồm nhiều thành phần có vòng đời khác nhau:

| Thành phần | Cách quản lý nên có |
|---|---|
| Image ứng dụng | Phiên bản và digest bất biến |
| Helm chart hoặc manifest | Phiên bản trong Git hoặc registry; ghi nhận commit hay digest tương ứng |
| Cấu hình môi trường | Quản lý có phiên bản, kiểm soát thay đổi và không chứa secret dạng văn bản công khai |
| Database migration | Script có thứ tự, có thể truy vết và có kế hoạch tương thích |
| Feature flag | Giá trị theo môi trường, có người sở hữu và lịch sử thay đổi |
| Secret | Lưu trong secret manager hoặc cơ chế bảo mật của nền tảng, tham chiếu theo tên/phiên bản được kiểm soát |

Do đó, ghi lại image digest là cần thiết nhưng chưa đủ để tái tạo toàn bộ release. Muốn phục hồi một release, cần biết cả image, phiên bản cấu hình, migration đã áp dụng và các thay đổi điều khiển hành vi liên quan.

## 3. Danh tính artifact: tag có thể đổi, digest xác định nội dung

### 3.1. Tag là tên dễ đọc, không phải định danh bất biến

Container registry thường cho phép gắn tag vào image, ví dụ:

~~~text
registry.example.com/catalog:1.4.2
registry.example.com/catalog:staging
registry.example.com/catalog:latest
~~~

Tag thuận tiện cho con người và pipeline, nhưng registry thường cho phép một tag được cập nhật để trỏ tới image khác. Nếu pipeline đẩy image mới lên tag `staging`, tag đó có thể không còn trỏ tới nội dung mà nhóm đã kiểm thử hôm trước. `latest` cũng chỉ là một tag thông thường, không phải cam kết rằng đó là bản mới nhất đã được phê duyệt.

Tag dạng phiên bản như `1.4.2` giúp tra cứu dễ hơn, nhưng chỉ an toàn khi quy trình registry thực sự ngăn ghi đè tag và nhóm kiểm soát quyền push. Không nên suy ra tính bất biến chỉ từ cách đặt tên.

### 3.2. Digest xác định nội dung theo hàm băm

Với OCI image, registry cung cấp digest, thường có dạng `sha256:<chuỗi-hex>`. Ví dụ minh họa:

~~~text
registry.example.com/catalog@sha256:0123456789abcdef... 
~~~

Chuỗi trên chỉ minh họa hình dạng; khi triển khai phải dùng digest đầy đủ do registry trả về. Tham chiếu theo digest gắn với nội dung đã được định danh, nên một tag được di chuyển sang image khác không làm thay đổi digest cũ.

| Cách tham chiếu | Điểm mạnh | Rủi ro hoặc giới hạn |
|---|---|---|
| `catalog:latest` | Ngắn, dễ dùng khi thử nghiệm | Có thể trỏ tới nội dung khác ở lần pull sau; khó tái hiện và rollback |
| `catalog:1.4.2` | Dễ đọc, dễ liên hệ với release | Vẫn có thể bị ghi đè nếu registry không khóa tag |
| `catalog@sha256:...` | Xác định nội dung cụ thể; phù hợp để triển khai và rollback | Khó đọc bằng mắt; cần lưu digest cùng metadata để truy vết |

Trong môi trường cần kiểm soát phát hành, nên lưu cả tag dễ đọc và digest. Tag giúp người vận hành nhận diện phiên bản; digest là tham chiếu triển khai có tính xác định.

### 3.3. Image đa kiến trúc

Một image có thể hỗ trợ nhiều kiến trúc CPU, chẳng hạn `linux/amd64` và `linux/arm64`. Registry khi đó có thể lưu một OCI image index/manifest list trỏ tới manifest riêng cho từng nền tảng. Digest được ghi nhận cho index có thể khác digest của manifest nền tảng mà node thực tế tải.

Vì vậy, khi kiểm tra image đang chạy trên cụm nhiều kiến trúc:

1. Ghi nhận digest của image index được pipeline phát hành.
2. Xác định node chạy Pod thuộc kiến trúc nào.
3. Kiểm tra image tham chiếu trong Pod spec và `imageID` do runtime báo cáo.
4. Hiểu rằng `imageID` có thể hiển thị digest manifest nền tảng thay vì digest index ban đầu.

Sự khác nhau này không tự động có nghĩa là sai artifact. Cần đối chiếu theo cấu trúc manifest và kiến trúc node.

## 4. Tạo và ghi nhận artifact có thể truy vết

Một quy trình build đáng tin cậy nên nối được artifact với mã nguồn và môi trường build. Bản ghi tối thiểu cho mỗi artifact nên có:

| Trường | Mục đích |
|---|---|
| Tên artifact và digest | Xác định chính xác nội dung được phát hành |
| Repository và commit | Truy ngược về mã nguồn tạo ra artifact |
| Pipeline run và thời điểm build | Tìm log, kết quả và người hoặc hệ thống khởi chạy build |
| Phiên bản builder và dependency | Hỗ trợ điều tra khác biệt giữa các lần build |
| Base image và lockfile | Kiểm soát các thành phần đầu vào quan trọng |
| Kết quả kiểm thử và quét bảo mật | Cung cấp bằng chứng trước khi phê duyệt phát hành |
| SBOM và provenance nếu có | Liệt kê thành phần phần mềm và mô tả nguồn gốc/quy trình tạo artifact |
| Chữ ký và danh tính người ký | Hỗ trợ xác minh artifact đến từ pipeline được tin cậy |

Digest xác định nội dung, nhưng tự nó không chứng minh nội dung an toàn, không có lỗ hổng hay được tạo bởi pipeline đáng tin. Chữ ký, provenance, SBOM, kiểm thử và chính sách xác minh bổ sung các bằng chứng khác nhau. Nhóm cần quy định rõ bằng chứng nào bắt buộc trước khi cho phép triển khai.

### 4.1. Ví dụ build và push image

Ví dụ dưới đây dùng Docker Buildx để build image đa kiến trúc và đẩy lên registry:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  --tag registry.example.com/catalog:1.4.2 \
  .
~~~

Sau khi push, truy vấn registry để lấy digest:

~~~bash
docker buildx imagetools inspect registry.example.com/catalog:1.4.2
~~~

Ghi lại digest đầy đủ trong metadata của lần build hoặc release record. Không tự tạo digest từ tên tag và không lấy digest của một lần build khác để thay thế. Quy trình CI/CD nên truyền digest do registry trả về sang bước kiểm thử và triển khai, thay vì resolve lại tag ở mỗi môi trường.

### 4.2. Build một lần, promote cùng artifact

Quy trình nên có dạng:

1. Build artifact từ commit đã xác định.
2. Đẩy artifact lên registry và lấy digest.
3. Kiểm thử chính artifact theo digest đó.
4. Phê duyệt artifact và các bằng chứng liên quan.
5. Promote cùng digest qua staging rồi production.
6. Ghi lại digest, cấu hình, người phê duyệt và kết quả sau triển khai.

Không nên build lại từ cùng commit riêng cho từng môi trường rồi mặc định các image là giống nhau. Builder, dependency, thời điểm tải package hoặc base image có thể thay đổi. Nếu vì lý do kỹ thuật buộc phải build riêng, cần có bằng chứng về tính tương đương và ghi nhận rõ artifact nào đã qua từng bước kiểm thử.

## 5. Khai báo artifact bất biến trong Kubernetes

Trong Kubernetes, trường `spec.template.spec.containers[].image` của Pod template xác định image mà container sẽ sử dụng. Để triển khai một nội dung cụ thể, dùng image reference theo digest.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app.kubernetes.io/name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/version: "1.4.2"
      annotations:
        delivery.example.com/source-commit: "a1b2c3d"
        delivery.example.com/image-digest: "sha256:REPLACE_WITH_FULL_DIGEST"
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog@sha256:REPLACE_WITH_FULL_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
~~~

`REPLACE_WITH_FULL_DIGEST` là chỗ giữ chỗ, phải thay bằng digest hợp lệ đầy đủ trước khi áp dụng manifest. Ví dụ giả định image có endpoint `/readyz` và cổng 8080. Readiness probe giúp Kubernetes chỉ đưa Pod đủ điều kiện phục vụ vào các endpoint phù hợp; nó không xác minh nguồn gốc hay độ an toàn của image.

`app.kubernetes.io/version` là nhãn dễ đọc để lọc và quan sát phiên bản. Digest được đặt trong annotation vì chuỗi digest có dấu `:` không phù hợp với cú pháp giá trị label Kubernetes. Annotation cũng giúp người vận hành tra cứu artifact gắn với Pod template. Hãy bảo đảm giá trị version và commit được tạo từ metadata thật của pipeline.

Với image tham chiếu bằng digest, nội dung được xác định rõ dù registry có tag khác trỏ tới đâu. `IfNotPresent` cho phép node dùng image đã có cache nếu phù hợp với digest; Kubernetes vẫn yêu cầu đúng nội dung được tham chiếu. Chính sách pull không thay thế việc xác minh chữ ký hoặc nguồn gốc artifact.

### 5.1. Triển khai và kiểm tra image đã khai báo

Áp dụng manifest rồi đợi rollout:

~~~bash
kubectl apply -f catalog-deployment.yaml
kubectl rollout status deployment/catalog
~~~

Kiểm tra image reference trong Pod template:

~~~bash
kubectl get deployment catalog \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="app")].image}{"\n"}'
~~~

Kiểm tra image khai báo và image ID mà runtime báo cáo trên các Pod:

~~~bash
kubectl get pods -l app.kubernetes.io/name=catalog \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
~~~

Lệnh custom-columns trên minh họa trường hợp container ứng dụng đứng đầu danh sách. Nếu Pod có sidecar hoặc nhiều container, hãy chỉ định đúng container khi kiểm tra. Trên cụm đa kiến trúc, cần diễn giải `imageID` theo loại manifest nền tảng như đã nêu ở phần trước.

Không nên chỉ nhìn tag trong giao diện quản trị rồi kết luận mọi Pod đang chạy cùng nội dung. Hãy kiểm tra Pod template, trạng thái container và metadata release; khi có nhiều replica, xác nhận tất cả Pod Ready thuộc đúng phiên bản dự kiến.

## 6. Artifact bất biến hỗ trợ từng chiến lược triển khai như thế nào?

Danh tính artifact giúp chiến lược triển khai có thể đo lường và khôi phục. Nếu không xác định được image cũ và mới, nhóm khó biết request nào đi tới phiên bản nào hoặc đang rollback về nội dung gì.

| Chiến lược | Cách dùng danh tính artifact | Điểm cần kiểm soát |
|---|---|---|
| **Recreate** | Ghi digest bản cũ và bản mới; cập nhật Deployment sang digest mới | Có khoảng dừng khi thay thế; rollback cần triển khai lại digest cũ và chờ Pod Ready |
| **Rolling Update** | Pod cũ và Pod mới chạy bằng hai digest đã biết trong thời gian chuyển tiếp | Hai phiên bản có thể cùng xử lý request; API, event và schema phải tương thích |
| **Blue-Green** | Deployment blue và green tham chiếu hai digest riêng; Service chuyển selector sang nhóm đã kiểm tra | Giữ nhóm cũ cùng digest và cấu hình đủ lâu để rollback; xác minh tuyến thực tế sau cutover |
| **Canary** | Stable và canary dùng digest riêng; telemetry phải gắn được với từng phiên bản | Chỉ tăng tỷ trọng khi đủ mẫu và chỉ số đạt ngưỡng; khi lỗi, rút lưu lượng khỏi đúng digest canary |

### 6.1. Rolling Update và thời gian chạy hỗn hợp

Trong Rolling Update, Kubernetes lần lượt tạo Pod mới và kết thúc Pod cũ theo `maxSurge`, `maxUnavailable` cùng trạng thái readiness. Có thời điểm hai digest cùng tồn tại sau một Service. Vì vậy, việc chỉ ghi nhận digest cuối cùng không đủ để điều tra một lỗi xảy ra giữa rollout.

Hãy gắn version vào log, metric hoặc trace để phân biệt request do Pod cũ và Pod mới xử lý. Kiểm tra khả năng tương thích của API, schema, cache và message contract trước khi bắt đầu. Khi rollout bị chững, xác định Pod nào chưa Ready và image digest của nó trước khi quyết định tiếp tục hay rollback.

### 6.2. Blue-Green và Canary

Với Blue-Green, nhóm blue và green nên có thông tin nhận diện rõ ràng. Trước khi chuyển Service, kiểm tra green bằng smoke test và health check; sau khi chuyển, xác minh backend thực sự nhận request. Nếu phát hiện lỗi, chuyển tuyến lại blue còn khỏe và theo dõi các kết nối đang xử lý.

Với Canary, cần gắn nhãn hoặc thuộc tính phiên bản trong telemetry để so sánh stable với canary. Một cấu hình routing 5% không bảo đảm đúng 5% request trong mọi cửa sổ ngắn; phân phối thực tế phụ thuộc controller, thuật toán cân bằng tải và đặc điểm kết nối. Đánh giá đủ số request, thời gian quan sát, error rate, p95 latency và chỉ số nghiệp vụ trước khi tăng tỷ trọng.

## 7. Rollback phải trỏ về artifact và cấu hình đã biết

Rollback hiệu quả cần câu trả lời cho bốn câu hỏi:

1. **Quay về artifact nào?** Lưu digest cũ, tag tham khảo và release record tương ứng.
2. **Dùng cấu hình nào?** Lưu phiên bản manifest, Helm chart, ConfigMap và các tham số có ảnh hưởng đến hành vi.
3. **Dữ liệu có tương thích không?** Xác định migration đã chạy, dữ liệu mới đã ghi và consumer nào đang sử dụng schema/API mới.
4. **Đã phục hồi thật chưa?** Kiểm tra Pod Ready, endpoint, request thành công, error rate, latency và chỉ số nghiệp vụ.

Ví dụ cập nhật Deployment về image digest cũ:

~~~bash
kubectl set image deployment/catalog \
  app=registry.example.com/catalog@sha256:REPLACE_WITH_OLD_FULL_DIGEST
kubectl rollout status deployment/catalog
~~~

Thay chỗ giữ chỗ bằng digest cũ đã lưu trong release record. Có thể dùng `kubectl rollout undo deployment/catalog` để quay về revision trước nếu lịch sử rollout còn phù hợp; sau thao tác, vẫn phải kiểm tra image reference và trạng thái thực tế. Không dựa vào tag `previous`, `stable` hoặc `latest` nếu không có cơ chế khóa và xác minh nội dung.

Rollback image không tự động hoàn tác database migration, giao dịch đã ghi, message đã phát hoặc thay đổi bên ngoài. Với thay đổi schema, nên áp dụng trình tự **expand–migrate–contract**:

1. **Expand:** thêm cấu trúc mới theo cách phiên bản cũ vẫn đọc/ghi được.
2. **Migrate:** chuyển dữ liệu có kiểm soát; nếu cần, hỗ trợ đọc và ghi tương thích trong giai đoạn hai phiên bản cùng chạy.
3. **Cutover:** chuyển lưu lượng và quan sát phiên bản mới.
4. **Contract:** chỉ xóa cấu trúc cũ sau khi hết cửa sổ rollback và xác nhận không còn consumer phụ thuộc.

Nếu bước contract đã loại bỏ dữ liệu hoặc cấu trúc mà bản cũ cần, khôi phục digest cũ có thể làm ứng dụng lỗi. Khi đó cần phương án phục hồi dữ liệu hoặc forward-fix đã được chuẩn bị riêng.

## 8. Bài thực hành: phát hành cùng một digest qua hai môi trường

Mục tiêu của bài lab là chứng minh staging và production sử dụng cùng artifact, quan sát được phiên bản đang phục vụ và có thể quay lại digest trước. Thực hiện trên namespace hoặc tài khoản cloud thử nghiệm.

### Bước 1: Build và ghi nhận

- Chọn commit cụ thể của ứng dụng demo `catalog`.
- Build image và push lên registry với tag phiên bản dễ đọc.
- Lấy digest đầy đủ từ registry.
- Lưu commit, pipeline run, digest, kết quả kiểm thử và kết quả quét bảo mật vào release record.

### Bước 2: Kiểm thử staging theo digest

- Triển khai image bằng tham chiếu `repository@sha256:...`.
- Chờ readiness đạt và chạy smoke test.
- Gửi request liên tục; ghi nhận response version, error rate và p95 latency.
- Đọc lại Pod spec và image ID để xác nhận image đã được kéo.

### Bước 3: Promote cùng digest sang production thử nghiệm

- Dùng đúng digest đã kiểm thử ở staging.
- Chỉ thay cấu hình môi trường cần thiết; không build lại image.
- Triển khai theo chiến lược được giao: Recreate, Rolling Update, Blue-Green hoặc Canary.
- Trong lúc triển khai, theo dõi số Pod Ready, phiên bản trong response/log và lượng request lỗi.

### Bước 4: Tạo lỗi có kiểm soát và rollback

- Dùng một phiên bản thử nghiệm có lỗi readiness hoặc lỗi ứng dụng đã chuẩn bị.
- Ghi nhận thời điểm phát hiện, tín hiệu cảnh báo và phạm vi request bị ảnh hưởng.
- Dừng rollout hoặc rút lưu lượng theo chiến lược đang thực hành.
- Khôi phục digest cũ cùng cấu hình tương thích.
- Xác nhận endpoint phục vụ lại, error rate và latency trở về mức chấp nhận được.

### Bước 5: Nộp bằng chứng

| Bằng chứng | Nội dung cần có |
|---|---|
| Release record | Commit, pipeline run, tag, digest, thời điểm build và kết quả kiểm tra |
| Staging và production | Digest đã triển khai ở mỗi môi trường; giải thích nếu có khác biệt |
| Trạng thái Kubernetes | Image reference, Pod Ready, image ID và phiên bản được quan sát |
| Kết quả phát hành | Timeline, request lỗi, p95 latency và thay đổi lưu lượng |
| Kết quả rollback | Digest được khôi phục, cấu hình tương ứng và bằng chứng dịch vụ ổn định |
| Đánh giá dữ liệu | Migration, API/event contract và khả năng tương thích giữa các phiên bản |

## 9. Checklist trước khi cho phép phát hành

- [ ] Đã xác định đơn vị triển khai và người chịu trách nhiệm.
- [ ] Artifact có tag dễ đọc và digest đầy đủ từ registry.
- [ ] Pipeline ghi lại commit, nguồn build, dependency và kết quả kiểm thử.
- [ ] Đã có bằng chứng bảo mật phù hợp với chính sách của nhóm, chẳng hạn scan, SBOM, provenance hoặc chữ ký.
- [ ] Staging và production dùng cùng digest đã được phê duyệt.
- [ ] Cấu hình và secret được quản lý riêng, có thể truy vết theo release.
- [ ] Có nhãn hoặc metadata để phân biệt phiên bản trong logs, metrics và traces.
- [ ] Đã xác nhận health check, dung lượng và khả năng tương thích dữ liệu.
- [ ] Đã lưu digest và cấu hình của release trước để rollback.
- [ ] Có tiêu chí dừng, người quyết định và cách xác nhận phục hồi.

**Kết quả cần đạt:** người học có thể chỉ ra đơn vị nào đang được triển khai, artifact được tạo từ commit nào, nội dung được định danh bằng digest nào, môi trường đang chạy cấu hình nào và cần dùng digest nào để rollback. Khi các thông tin này rõ ràng, Recreate, Rolling Update, Blue-Green và Canary mới có thể được so sánh và vận hành bằng bằng chứng thay vì dựa vào tên tag hoặc giả định.
