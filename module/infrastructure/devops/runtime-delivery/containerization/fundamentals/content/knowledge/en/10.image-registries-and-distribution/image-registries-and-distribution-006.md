# Kéo hoặc triển khai image bằng digest để cố định nội dung

Trong chương **Registry và phân phối image có kiểm soát**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi một image được lưu trong registry, tag giúp con người gọi tên phiên bản nhưng có thể được cập nhật để trỏ tới nội dung khác. Digest nhận diện nội dung cụ thể của manifest hoặc image index, vì vậy phù hợp để cố định image được kéo và triển khai.

Triển khai bằng digest giúp các môi trường kiểm thử và production sử dụng cùng tham chiếu nội dung đã được phê duyệt. Cách làm này giảm rủi ro tag bị ghi đè giữa hai lần pull, hỗ trợ truy vết release và làm cho cấu hình triển khai có thể kiểm tra được. Tuy nhiên, digest chỉ xác định nội dung; nó không tự chứng minh image an toàn hoặc do nhà phát hành đáng tin cậy tạo ra.

## 1. Tag và digest trong image reference

Một image reference thường có dạng:

```text
registry.example.com/team/orders-api:1.4.2
```

Trong đó registry, namespace và repository xác định vị trí image; `1.4.2` là tag. Registry có thể cho phép cập nhật tag để trỏ tới manifest khác. Vì vậy, hai lần pull cùng tag ở hai thời điểm khác nhau có thể nhận nội dung khác nhau.

Digest là mã nhận diện được tính từ byte của một đối tượng image trong registry, thường có dạng SHA-256:

```text
registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Phần sau `@` là digest đầy đủ. Với SHA-256, chuỗi hex có 64 ký tự. Placeholder trong ví dụ cần được thay bằng giá trị thực lấy từ registry hoặc kết quả push; digest rút gọn không phải tham chiếu hợp lệ.

Có thể kết hợp tag và digest trong một reference:

```text
registry.example.com/team/orders-api:1.4.2@sha256:<64-ky-tu-hex>
```

Tag giúp nhận biết release; digest xác định nội dung mà client yêu cầu. Khi reference có digest, digest là phần định danh nội dung có tính quyết định. Nếu tag được chuyển sang manifest khác sau đó, reference chứa digest vẫn trỏ tới đối tượng nội dung đã xác định.

| Đặc điểm | Tag | Digest |
| --- | --- | --- |
| Dễ đọc | Có, thường dùng phiên bản hoặc kênh release | Ít thân thiện hơn, là chuỗi hash dài |
| Có thể thay đổi nội dung được tham chiếu | Có, nếu registry cho phép cập nhật tag | Không đổi nếu nội dung đối tượng không đổi |
| Phù hợp cho | Tìm kiếm, phân loại và chọn release | Pin image, triển khai tái lập và truy vết |
| Bảo đảm nguồn gốc đáng tin cậy | Không | Không |

## 2. Digest nhận diện manifest hay image index?

Image OCI trong registry có thể được đại diện bởi một image manifest hoặc một image index. Manifest tham chiếu tới config và các layer của một image cụ thể. Image index (tương tự manifest list) chứa các descriptor trỏ tới manifest theo nền tảng, chẳng hạn `linux/amd64` và `linux/arm64`.

```mermaid
flowchart TD
    A[OCI Image Index digest] --> B[Manifest linux/amd64]
    A --> C[Manifest linux/arm64]
    B --> D[Config AMD64 + layers]
    C --> E[Config ARM64 + layers]
```

Nếu pin digest của image index đa kiến trúc, reference cố định danh sách manifest và runtime chọn biến thể phù hợp với nền tảng node. Cách này hữu ích khi cùng một cấu hình triển khai chạy trên cụm có cả máy AMD64 và ARM64.

Nếu pin digest của một manifest con, reference chỉ tới biến thể nền tảng cụ thể. Nó phù hợp khi muốn triển khai chính xác một platform, nhưng sẽ không tự chọn biến thể khác cho node có kiến trúc khác.

| Digest được pin | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| Digest của image index | Cố định tập manifest đa nền tảng | Cụm có nhiều kiến trúc hoặc cần một reference chung |
| Digest của manifest platform | Cố định image cho một OS/architecture cụ thể | Môi trường đồng nhất hoặc triển khai platform đã xác định |

Khi kiểm tra digest, cần biết công cụ đang hiển thị digest của index hay manifest con. Không nên nhầm digest manifest với image ID mà Docker hiển thị cho config object hoặc digest của từng layer.

## 3. Lấy digest từ registry sau khi build hoặc push

Sau khi build và push image, hãy ghi lại digest mà registry xác nhận. Với Docker Buildx:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/orders-api:1.4.2 \
  --push .
```

Buildx hiển thị digest của kết quả được push trong output. Lưu digest này cùng release metadata, commit, build number và thông tin kiểm thử. Không chỉ lưu tag rồi tra lại tag sau đó, vì tag có thể đã được cập nhật.

Để xem image metadata từ registry:

```bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
```

Kết quả thường hiển thị digest của đối tượng registry và các manifest con theo platform. Với image đơn kiến trúc, registry có thể trả về manifest trực tiếp thay vì index.

Sau khi pull image, có thể kiểm tra các repository digest được Docker ghi nhận:

```bash
docker pull registry.example.com/team/orders-api:1.4.2

docker image inspect registry.example.com/team/orders-api:1.4.2 \
  --format '{{json .RepoDigests}}'
```

`RepoDigests` có thể chứa reference repository theo digest. Trường này có thể rỗng với image được build cục bộ hoặc chưa có liên kết repository tương ứng. Trường `.Id` của `docker image inspect` thường là image config digest, không nhất thiết là digest manifest/index dùng để pull từ registry.

## 4. Kéo image bằng digest

Khi đã có digest đầy đủ, dùng repository kèm `@sha256:` để pull:

```bash
docker pull registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Docker yêu cầu registry trả về đúng đối tượng nội dung có digest được chỉ định. Nếu digest không tồn tại trong repository, bị nhập sai hoặc registry không còn lưu đối tượng đó, thao tác pull sẽ thất bại.

Với image đa kiến trúc, engine thường chọn manifest con phù hợp với nền tảng máy đích khi reference là digest của image index. Có thể chỉ định platform khi cần kiểm tra rõ ràng:

```bash
docker pull \
  --platform linux/arm64 \
  registry.example.com/team/orders-api@sha256:<index-digest>
```

Nếu digest là manifest chỉ dành cho `linux/amd64`, yêu cầu `linux/arm64` sẽ không thể biến manifest đó thành image ARM64. Hãy kiểm tra platform được index cung cấp trước khi triển khai.

### Xác thực khi pull từ private registry

Với registry riêng, client cần thông tin xác thực phù hợp:

```bash
docker login registry.example.com
docker pull registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Không ghi mật khẩu hoặc access token trực tiếp vào script, Dockerfile hay lệnh được lưu trong lịch sử dùng chung. Dùng credential helper hoặc cơ chế secret phù hợp với môi trường CI/CD. Đảm bảo node hoặc runtime triển khai có quyền đọc repository trước khi phát hành.

## 5. Chạy đúng image đã pin

Sau khi pull, chạy container bằng cùng digest:

```bash
docker run -d \
  --name orders-api \
  -p 127.0.0.1:8080:8080 \
  registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Không pull bằng digest rồi chuyển sang chạy bằng tag mutable nếu mục tiêu là cố định nội dung. Nếu tag được cập nhật, lệnh chạy theo tag có thể chọn image khác.

Để xác nhận container được tạo từ reference nào, có thể xem cấu hình container và image ID:

```bash
docker inspect orders-api --format '{{.Config.Image}}'
docker inspect orders-api --format '{{.Image}}'
docker image inspect registry.example.com/team/orders-api@sha256:<64-ky-tu-hex> \
  --format '{{.Id}} {{json .RepoDigests}}'
```

`.Config.Image` cho biết image reference được dùng khi tạo container; `.Image` là image ID mà container đang sử dụng. Đối chiếu reference digest với metadata local và release record giúp truy vết nội dung đã chạy. Không dùng image ID thay cho registry digest trong cấu hình deploy nếu mục tiêu là pull image trên node khác.

## 6. Triển khai bằng digest trong Docker Compose

Trong Compose, đặt trường `image` thành repository reference theo digest:

```yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
    ports:
      - "127.0.0.1:8080:8080"
    restart: unless-stopped
```

Trước khi khởi chạy, kiểm tra cấu hình đã được phân giải:

```bash
docker compose config
docker compose pull api
docker compose up -d api
docker compose ps
```

`docker compose pull` tải image được khai báo. `docker compose up -d` tạo hoặc thay container theo cấu hình. Vì digest cố định nội dung, các lần chạy với cùng file Compose sẽ yêu cầu cùng đối tượng image, miễn là registry còn lưu image và node có thể truy cập registry.

Khi phát hành phiên bản mới, cập nhật digest trong file Compose bằng digest mới đã được kiểm thử. Không cần đổi tên tag để thay nội dung production; release metadata nên lưu cả tag phiên bản dễ đọc và digest thực tế.

### Quản lý digest qua biến môi trường

Có thể đưa reference vào biến môi trường để dễ thay release:

```yaml
services:
  api:
    image: ${ORDERS_API_IMAGE}
```

File `.env` của môi trường triển khai:

```dotenv
ORDERS_API_IMAGE=registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Giá trị phải chứa digest đầy đủ. Hãy kiểm tra đầu ra `docker compose config` và bảo vệ file chứa cấu hình nhạy cảm nếu có. Không dùng biến môi trường làm lý do để bỏ qua việc ghi lại digest đã triển khai.

## 7. Triển khai bằng digest trong Kubernetes

Trong Kubernetes, trường `image` của container spec có thể tham chiếu image bằng digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
```

Khi manifest thay đổi digest, Pod template thay đổi và Deployment có thể tạo ReplicaSet mới để rollout. `imagePullPolicy: IfNotPresent` cho phép node dùng image có sẵn nếu đúng reference đã được cache; nếu chưa có, kubelet sẽ pull từ registry. Với digest, nội dung của reference vẫn cố định ngay cả khi node có cache.

Áp dụng manifest và theo dõi rollout:

```bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/orders-api
kubectl get pods -l app=orders-api -o wide
kubectl describe deployment orders-api
```

Kiểm tra image reference trong Pod:

```bash
kubectl get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[0].image}{"\n"}{end}'
```

Trường `.spec.containers[].image` hiển thị reference được khai báo. Để xem image ID/digest mà runtime báo cáo sau khi pull, kiểm tra `.status.containerStatuses[].imageID` hoặc dùng `kubectl describe pod`. Cách hiển thị `imageID` có thể khác giữa container runtime; cần đối chiếu với digest của manifest/index và platform tương ứng.

### Private registry trong Kubernetes

Nếu registry yêu cầu xác thực, tạo image pull secret theo chính sách cluster và tham chiếu trong Pod spec:

```yaml
spec:
  imagePullSecrets:
    - name: registry-credentials
  containers:
    - name: api
      image: registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Secret phải tồn tại trong cùng namespace với Pod. Quyền truy cập secret cần được giới hạn và xoay vòng theo chính sách bảo mật. Digest pinning không thay thế xác thực registry; node vẫn cần quyền pull image khi cache không có đối tượng tương ứng.

## 8. Image index đa kiến trúc và lựa chọn platform

Một digest của image index có thể bao gồm các manifest cho nhiều platform. Khi triển khai cùng reference lên node AMD64 và ARM64, runtime chọn manifest phù hợp nếu index có biến thể tương ứng.

```text
orders-api@sha256:<index-digest>
        |
        +-- linux/amd64 -> manifest digest A
        |
        +-- linux/arm64 -> manifest digest B
```

Đây là cách thuận tiện để một Deployment hoặc Compose file sử dụng cùng reference trên nhiều kiến trúc. Tuy nhiên, cùng digest index không có nghĩa mọi node tải cùng byte layer: mỗi platform có thể chọn manifest và layer khác nhau. Digest index cố định tập lựa chọn; manifest digest cố định một biến thể cụ thể.

Kiểm tra các platform:

```bash
docker buildx imagetools inspect registry.example.com/team/orders-api@sha256:<index-digest>
```

Nếu image không có manifest phù hợp với node, Pod hoặc container có thể thất bại khi pull với lỗi không tìm thấy manifest/platform tương thích. Cần build và publish đủ platform hoặc điều phối workload lên node có kiến trúc phù hợp.

## 9. Quy trình promote cùng digest qua các môi trường

Một quy trình release có kiểm soát thường build image một lần, sau đó kiểm thử và promote chính digest đó qua các môi trường:

```mermaid
flowchart TD
    A[Commit source] --> B[CI build image]
    B --> C[Push tag phiên bản]
    C --> D[Thu nhận digest từ registry]
    D --> E[Scan và xác minh image]
    E --> F[Deploy staging bằng digest]
    F --> G[Kiểm thử và phê duyệt]
    G --> H[Deploy production cùng digest]
    H --> I[Lưu release record và trạng thái rollout]
```

Các bước gợi ý:

1. CI build image từ một commit cụ thể và push lên registry.
2. Ghi lại tag phiên bản, digest, commit, builder và thời điểm phát hành.
3. Quét lỗ hổng, tạo SBOM và xác minh chữ ký/provenance theo chính sách.
4. Deploy staging bằng digest; chạy smoke test và kiểm thử tích hợp.
5. Sau phê duyệt, dùng chính digest đó trong production.
6. Ghi nhận digest, platform, rollout status và cấu hình liên quan.

Promote cùng digest giúp tránh trường hợp staging kiểm thử nội dung A nhưng production pull tag đã chuyển sang nội dung B. Nếu copy image giữa hai registry, hãy xác minh digest ở registry đích; một số thao tác chuyển đổi media type hoặc tái tạo manifest có thể tạo digest khác. Khi digest thay đổi, cần coi đó là một đối tượng reference mới và kiểm tra lại nội dung/metadata trước khi promote.

## 10. Cập nhật image và rollback

Digest pinning không có nghĩa là cố định image mãi mãi. Khi phát hành bản vá hoặc phiên bản mới, CI tạo digest mới. Quy trình triển khai cập nhật reference từ digest cũ sang digest mới, kiểm thử và theo dõi rollout.

Ví dụ trong Kubernetes, thay image reference:

```bash
kubectl set image deployment/orders-api \
  api=registry.example.com/team/orders-api@sha256:<new-digest>

kubectl rollout status deployment/orders-api
```

Nếu rollout có vấn đề, có thể rollback về revision trước:

```bash
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api
```

Rollback chỉ thành công nếu image digest cũ còn được registry lưu trữ hoặc node còn cache image phù hợp, đồng thời cấu hình và dữ liệu vẫn tương thích. Registry retention policy cần giữ các digest còn được release hoặc rollback policy tham chiếu. Không xóa image cũ ngay sau khi phát hành bản mới nếu hệ thống còn cần rollback hoặc điều tra.

Với Docker Compose, rollback thường là đưa file cấu hình về digest release trước rồi chạy lại `docker compose up -d`. Nên lưu các file cấu hình hoặc release artifact bất biến cho từng lần phát hành.

## 11. Pull policy, cache và khả năng truy cập registry

Digest giúp reference nội dung bất biến nhưng không loại bỏ yêu cầu vận hành registry. Node cần có quyền truy cập registry khi image chưa có trong local cache. Nếu registry bị gián đoạn hoặc credential hết hạn, Pod mới có thể không khởi động dù digest là chính xác.

Trong Kubernetes:

- `IfNotPresent` dùng image đã có trên node nếu runtime nhận diện đúng reference; nếu chưa có thì pull.
- `Always` yêu cầu kubelet hỏi registry để phân giải reference khi khởi chạy container, nhưng các layer đã có vẫn có thể được tái sử dụng theo digest.
- `Never` không pull; container chỉ chạy nếu image tương ứng đã có sẵn trên node.

Với image được pin digest, `IfNotPresent` thường là lựa chọn hợp lý cho cluster có registry access ổn định và cache được quản lý. `Always` có thể phù hợp với chính sách yêu cầu kiểm tra registry mỗi lần khởi chạy. `Never` chỉ dùng khi có quy trình preload image được kiểm soát.

Đảm bảo registry có tính sẵn sàng, TLS hợp lệ, DNS/network ổn định, credential hợp lệ và retention đủ dài. Digest không thể tải image nếu đối tượng đã bị xóa khỏi registry và không còn bản sao nào có thể truy cập.

## 12. Digest không thay thế xác minh bảo mật

Digest xác nhận định danh nội dung, không xác nhận người tạo, quy trình build hoặc mức an toàn của image. Một image có lỗ hổng hoặc chứa mã độc vẫn có digest hợp lệ.

Trước khi triển khai digest, có thể kết hợp các kiểm soát:

| Kiểm soát | Mục đích |
| --- | --- |
| Image signature | Xác minh image được ký bởi danh tính được tin cậy |
| Provenance/attestation | Kiểm tra source, workflow và builder tạo ra image |
| SBOM | Biết package và thành phần có trong image |
| Vulnerability scanning | Phát hiện lỗ hổng đã biết trong package và base image |
| Admission policy | Chặn workload không đáp ứng chính sách trước khi chạy |
| Registry access control | Giới hạn ai có thể push, pull hoặc xóa image |

Ví dụ, một quy trình có thể yêu cầu image phải có chữ ký hợp lệ và provenance từ CI được phê duyệt trước khi admission controller cho phép Pod sử dụng digest. Công cụ xác minh cụ thể tùy nền tảng; hãy tuân theo trust root và policy của tổ chức.

## 13. Lỗi thường gặp khi pull hoặc deploy bằng digest

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `manifest unknown` hoặc không tìm thấy digest | Sai digest/repository hoặc registry đã xóa đối tượng | Lấy lại digest từ release record và kiểm tra retention |
| `no matching manifest` | Digest trỏ tới manifest không hỗ trợ platform node | Kiểm tra index và platform; build/publish đúng kiến trúc |
| Pull bị `unauthorized` | Thiếu quyền hoặc credential registry hết hạn | Kiểm tra `docker login`, imagePullSecret và quyền repository |
| Staging và production chạy khác nội dung | Một môi trường dùng tag mutable thay vì digest hoặc dùng digest khác | Đối chiếu release record, image reference và runtime imageID |
| Rollback không pull được image cũ | Registry đã garbage collect hoặc xóa digest cũ | Điều chỉnh retention và lưu release artifact cần thiết |
| Digest sau khi copy registry khác | Manifest/media type bị chuyển đổi hoặc tạo lại | Xác minh digest tại registry đích và cập nhật release record |
| `docker image inspect .Id` không khớp registry digest | `.Id` là config digest, không phải manifest/index digest | Kiểm tra `RepoDigests` và `imagetools inspect` |
| Pod không khởi động dù digest đúng | Node không truy cập registry, thiếu disk hoặc lỗi runtime | Kiểm tra Pod events, kubelet/runtime log và image cache |

Khi điều tra, ghi nhận đầy đủ repository, digest, platform, node, image reference trong spec và imageID runtime báo cáo. Tránh thay tag hoặc xóa cache trước khi lưu lại thông tin để truy vết.

## 14. Checklist triển khai image bằng digest

| Hạng mục | Cần xác nhận |
| --- | --- |
| Nguồn digest | Lấy từ kết quả push hoặc registry đáng tin cậy |
| Digest đầy đủ | Dùng chuỗi SHA-256 đầy đủ, không dùng giá trị rút gọn |
| Loại đối tượng | Biết digest là image index hay manifest platform |
| Platform | Image có biến thể phù hợp với kiến trúc node |
| Registry access | Node/engine có TLS, DNS, network và credential hợp lệ |
| Cấu hình deploy | Compose/Kubernetes dùng reference `repository@sha256:...` |
| Release record | Lưu tag, digest, commit, platform và kết quả kiểm thử |
| Supply chain | Xác minh chữ ký, provenance, SBOM và scan theo policy |
| Rollback | Digest cũ còn được giữ và dữ liệu tương thích |
| Retention | Registry không xóa digest còn được triển khai hoặc cần rollback |

## Những ngộ nhận thường gặp

**“Tag phiên bản như `1.4.2` luôn bất biến.”** Registry có thể cho phép ghi đè tag. Nếu cần cố định nội dung, dùng digest và cân nhắc immutable tag policy.

**“Digest của index và manifest con giống nhau.”** Index và mỗi manifest con là các đối tượng khác nhau, có digest riêng. Index digest phù hợp cho reference đa kiến trúc; manifest digest cố định một platform.

**“Dùng digest là bảo đảm image an toàn.”** Digest chỉ nhận diện nội dung. Cần xác minh chữ ký, provenance, SBOM và lỗ hổng theo chính sách.

**“Pull bằng digest rồi chạy bằng tag vẫn giữ nguyên nội dung.”** Tag có thể đã chuyển sang image khác. Hãy dùng cùng digest trong lệnh chạy và cấu hình triển khai.

**“Pin digest khiến registry không còn cần thiết.”** Node vẫn cần pull nếu image chưa có cache. Registry phải giữ đối tượng và cấp quyền truy cập cho runtime.

**“Một digest index có nghĩa mọi node chạy cùng một manifest.”** Node AMD64 và ARM64 có thể chọn manifest con khác nhau từ cùng index digest. Index cố định tập lựa chọn đa kiến trúc.

**“Rollback luôn dùng được digest cũ.”** Registry có thể đã xóa đối tượng cũ. Cần retention và release record đủ lâu cho nhu cầu rollback.

## Kết luận

Kéo và triển khai image bằng digest giúp cố định nội dung được tham chiếu, tránh phụ thuộc vào tag có thể thay đổi và hỗ trợ promote cùng một release qua staging, production. Hãy lấy digest từ kết quả push hoặc registry, xác định đó là digest của image index hay manifest cụ thể, rồi dùng reference `registry/repository@sha256:...` nhất quán trong Docker, Compose hoặc Kubernetes.

Để triển khai đáng tin cậy, cần kiểm tra platform, registry access, credential, retention và trạng thái rollout; đồng thời xác minh chữ ký, provenance và thành phần image theo chính sách bảo mật. Digest cũ phải được giữ nếu còn cần rollback. Khi kết hợp pin digest với release metadata và quy trình cập nhật có kiểm soát, nhóm vận hành có thể biết chính xác image nào đã được kiểm thử và đang chạy trong từng môi trường.
