# Ghim digest nhưng vẫn có kế hoạch cập nhật bản vá

## Bối cảnh và mục tiêu

Container image thường được tham chiếu bằng tên repository và tag, ví dụ nginx:1.27 hoặc alpine:3.21. Tag dễ đọc và thuận tiện cho việc chọn phiên bản, nhưng registry có thể cho phép tag trỏ sang nội dung khác theo thời gian. Nếu một pipeline kéo image bằng tag vào hai thời điểm khác nhau, hai lần triển khai có thể nhận hai image khác nhau dù file cấu hình không đổi.

Digest giải quyết vấn đề nhận diện nội dung. Một digest như sha256:... là mã băm của manifest hoặc image index trong registry. Khi tham chiếu image bằng digest, hệ thống yêu cầu đúng nội dung có digest đó. Đây là cách pin image để triển khai có thể truy vết và lặp lại.

Tuy nhiên, pin digest không có nghĩa image tự nhận bản vá mới. Digest là định danh bất biến của nội dung; khi upstream phát hành image đã vá, digest mới sẽ khác digest cũ. Nếu cấu hình tiếp tục ghim digest cũ, workload vẫn chạy image cũ cho đến khi người vận hành cập nhật tham chiếu.

Vì vậy, quy trình an toàn cần kết hợp hai mục tiêu:

- **Pin digest khi build và deploy** để xác định chính xác image đã được kiểm thử và phê duyệt.
- **Theo dõi bản phát hành và lỗ hổng** để chủ động cập nhật sang digest mới sau khi đánh giá, kiểm thử và triển khai.

Bài học thuộc chương **An toàn image và nền tảng chuỗi cung ứng phần mềm** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt tag, manifest digest, image index digest, platform manifest digest và local image ID.
- Giải thích vì sao tag có thể thay đổi còn digest nhận diện nội dung cụ thể.
- Ghim digest cho base image, image trung gian và image triển khai.
- Hiểu tác động của digest khi image hỗ trợ nhiều kiến trúc CPU.
- Theo dõi bản vá và thay đổi digest có kiểm soát.
- Dùng scanner, SBOM, chữ ký và provenance để đánh giá image mới.
- Tự động phát hiện image upstream mới mà vẫn giữ bước review.
- Kiểm thử và rollout image digest mới theo từng giai đoạn.
- Giữ digest trước đó để rollback có căn cứ.
- Thiết kế chính sách cập nhật để tránh cả triển khai không xác định lẫn ghim image lỗi thời.

## Tag và digest khác nhau như thế nào?

### Tag là nhãn tham chiếu có thể thay đổi

Một image reference thường có dạng:

    registry.example.com/team/api:2.4.1

Trong đó:

- registry.example.com là registry.
- team/api là repository.
- 2.4.1 là tag.

Tag là tên do registry quản lý. Registry có thể cho phép cập nhật tag để trỏ sang manifest khác. Ví dụ, tag stable hôm nay trỏ đến digest A, ngày mai được chuyển sang digest B sau khi nhà phát hành cập nhật image.

Tag giúp con người chọn phiên bản dễ dàng, nhưng chỉ riêng tag không đảm bảo cùng một nội dung được kéo về ở mọi thời điểm. Ngay cả tag có vẻ cố định như 2.4.1 cũng phụ thuộc chính sách bất biến tag của registry và nhà phát hành. Không phải registry nào cũng khóa tag theo mặc định.

Tag latest cũng chỉ là một tag thông thường, không phải cơ chế tự chọn phiên bản mới nhất theo chuẩn OCI và không bảo đảm an toàn hay ổn định.

### Digest định danh nội dung

Một image reference có thể được ghim bằng digest:

    registry.example.com/team/api@sha256:0123456789abcdef...

Digest là kết quả băm mật mã của nội dung manifest hoặc index. Nếu bất kỳ byte nào thuộc nội dung được băm thay đổi, digest cũng thay đổi.

Một tham chiếu có cả tag và digest:

    registry.example.com/team/api:2.4.1@sha256:0123456789abcdef...

Trong dạng này, digest quyết định nội dung được lấy. Tag còn lại giúp con người đọc được ý định phiên bản, nhưng không làm digest tự cập nhật nếu tag chuyển sang nội dung mới.

Digest không chứng minh image an toàn, do đúng nhà phát hành tạo ra hoặc không chứa lỗ hổng. Nó chỉ xác định chính xác nội dung. Muốn xác minh nguồn gốc và độ tin cậy, cần thêm chữ ký, provenance, chính sách registry và kết quả scan.

### So sánh tag và digest

| Tiêu chí | Tag | Digest |
|---|---|---|
| Dễ đọc | Thường dễ đọc, ví dụ 2.4.1 | Chuỗi hash dài |
| Có thể đổi nội dung được tham chiếu | Có, tùy registry và chính sách | Không nếu giữ nguyên digest |
| Nhận diện chính xác nội dung | Không đảm bảo nếu chỉ dùng tag | Có, theo nội dung được băm |
| Phù hợp cho | Theo dõi phiên bản và chọn release | Pin nội dung đã kiểm thử/phê duyệt |
| Tự nhận bản vá mới | Có thể nếu tag được di chuyển và client kéo lại | Không |
| Cần quy trình cập nhật | Có, để đánh giá tag mới | Có, để cập nhật sang digest mới |

Cách vận hành phổ biến là dùng tag để theo dõi release và digest để triển khai nội dung đã duyệt.

## Digest của manifest, index và image ID

Không phải mọi giá trị SHA-256 nhìn thấy trong công cụ đều là cùng một loại digest.

### OCI image manifest

Manifest mô tả cấu trúc image cho một nền tảng cụ thể. Nó tham chiếu image config và các layer blob. Digest của manifest xác định chính xác nội dung manifest đó.

Ví dụ khái quát:

    Image manifest
       |
       +-- config descriptor (digest)
       |
       +-- layer descriptor 1 (digest)
       |
       +-- layer descriptor 2 (digest)

Khi pull theo manifest digest, client lấy đúng manifest và các blob mà manifest tham chiếu.

### OCI image index và multi-platform image

Một image có thể hỗ trợ nhiều kiến trúc như linux/amd64 và linux/arm64. Registry có thể lưu một image index (trước đây thường gọi manifest list) chứa descriptor đến manifest tương ứng từng platform.

    Image index digest
       |
       +-- linux/amd64 manifest digest
       |
       +-- linux/arm64 manifest digest
       |
       +-- linux/arm/v7 manifest digest

Pin digest của index giúp giữ nguyên tập manifest platform được công bố tại index đó. Khi chạy trên kiến trúc khác nhau, runtime chọn manifest tương ứng từ index. Nội dung thực tế được tải cho từng máy có thể khác nhau theo platform nhưng vẫn thuộc cùng index đã pin.

Nếu pin digest của một platform manifest riêng, tham chiếu đó chỉ phù hợp với platform tương ứng. Điều này có thể gây lỗi khi triển khai cùng cấu hình lên node kiến trúc khác.

Vì vậy, trước khi pin digest, hãy xác định muốn ghim:

- Index digest để giữ tập platform của release.
- Platform manifest digest để cố định nội dung cho một kiến trúc cụ thể.

### Local image ID khác registry digest

Docker image ID thường là digest của image configuration object trong local image store. Nó không nhất thiết bằng digest của registry manifest hoặc image index.

Các giá trị thường gặp:

- RepoDigests: tham chiếu repository kèm digest manifest đã kéo.
- Id: image ID của config trong local engine.
- Manifest digest: digest của manifest/index trong registry.
- Layer digest: digest của layer blob.

Không so sánh hai chuỗi hash chỉ vì chúng đều bắt đầu bằng sha256:. Cần biết đối tượng được băm là config, manifest, index hay layer.

### Xem digest của image

Có thể xem thông tin registry bằng:

    docker buildx imagetools inspect nginx:1.27

Lệnh hiển thị manifest/index và các platform được công bố. Với image đã pull, có thể kiểm tra local metadata:

    docker image inspect nginx:1.27

Hoặc lọc RepoDigests:

    docker image inspect \
      --format '{{json .RepoDigests}}' \
      nginx:1.27

Đầu ra phụ thuộc image, registry và cách engine lưu metadata. Nếu cần biết chính xác digest nào sẽ được deploy, hãy ghi lại reference đầy đủ sau khi resolve và dùng reference digest trong cấu hình.

## Ghim digest trong Dockerfile

### Ghim base image

Dockerfile có thể dùng tag:

    FROM alpine:3.21

Để cố định nội dung base image, ghim digest:

    FROM alpine:3.21@sha256:<approved-index-or-manifest-digest>

Nếu có nhiều lệnh FROM trong multi-stage build, cần ghim từng base image:

    FROM golang:1.24@sha256:<go-base-digest> AS build

    FROM alpine:3.21@sha256:<runtime-base-digest>
    COPY --from=build /app /app
    ENTRYPOINT ["/app"]

Không nên chỉ ghim stage cuối mà bỏ quên build stage. Build stage có thể chứa compiler, package manager và công cụ có lỗ hổng; nội dung của nó vẫn ảnh hưởng artifact cuối cùng.

### Digest không tự làm mới base image

Giả sử Dockerfile đang dùng:

    FROM alpine:3.21@sha256:<digest-A>

Nhà phát hành phát hành image mới đã cập nhật package bảo mật, tag 3.21 chuyển sang digest B. Dockerfile vẫn trỏ digest A, nên build tiếp theo vẫn dùng nội dung A.

Đây là hành vi có chủ đích: build không âm thầm đổi base image chỉ vì tag upstream đã di chuyển. Để nhận bản vá, phải cập nhật digest trong Dockerfile:

    FROM alpine:3.21@sha256:<digest-B>

Sau đó build lại image ứng dụng, scan, test và phát hành artifact mới.

### Kết hợp tag và digest

Giữ cả tag và digest giúp reviewer thấy phiên bản dự kiến:

    FROM alpine:3.21@sha256:<approved-digest>

Tag cung cấp ngữ cảnh release; digest là định danh nội dung. Khi cập nhật bản vá, thay digest theo manifest mới và cập nhật tag nếu release label cũng thay đổi.

Không nên copy digest từ một bài hướng dẫn hoặc một môi trường khác. Digest phải được lấy từ registry đáng tin cậy và xác minh với đúng repository, tag, platform và chính sách tổ chức.

## Ghim digest khi chạy container

### Docker run

Thay vì:

    docker run -d --name api registry.example.com/team/api:2.4.1

Dùng:

    docker run -d \
      --name api \
      registry.example.com/team/api:2.4.1@sha256:<approved-digest>

Runtime sẽ lấy nội dung theo digest. Nếu tag 2.4.1 được registry chuyển sang digest khác, tham chiếu đã ghim vẫn chỉ đến digest được khai báo.

### Docker Compose

Trong Compose:

    services:
      api:
        image: registry.example.com/team/api:2.4.1@sha256:<approved-digest>

Cấu hình này làm cho mô hình triển khai xác định rõ image đã được phê duyệt. Khi cập nhật bản vá, thay digest trong pull request thay vì chỉ đổi tag rồi hy vọng runtime kéo được nội dung mới.

Có thể kiểm tra cấu hình đã resolve:

    docker compose config

Sau đó pull và triển khai theo quy trình:

    docker compose pull api
    docker compose up -d api

Kiểm tra image/container thực tế sau rollout:

    docker compose ps
    docker inspect <container-id>

Lưu lại digest đã triển khai trong release record hoặc deployment metadata.

### Kubernetes

Trong Pod hoặc Deployment manifest:

    spec:
      containers:
        - name: api
          image: registry.example.com/team/api:2.4.1@sha256:<approved-digest>
          imagePullPolicy: IfNotPresent

Kubernetes hỗ trợ image reference theo digest. Khi image được ghim bằng digest, nội dung được chỉ định là bất biến. imagePullPolicy vẫn điều khiển thời điểm kubelet yêu cầu pull image; nó không thay digest đã khai báo.

Nếu image chỉ dùng tag và tag là latest, mặc định pull policy thường là Always. Với tag khác hoặc image chỉ có digest, mặc định thường là IfNotPresent nếu không chỉ định rõ. Hãy đặt policy theo mục tiêu vận hành và hiểu rằng pull policy không thay thế pin digest.

Có thể kiểm tra image đã khai báo:

    kubectl get deployment api -o jsonpath='{.spec.template.spec.containers[*].image}'

Kiểm tra imageID của container đang chạy:

    kubectl get pod <pod-name> -o jsonpath='{.status.containerStatuses[*].imageID}'

Định dạng imageID phụ thuộc container runtime và có thể bao gồm digest của manifest hoặc identifier mà runtime báo cáo. Đối chiếu với digest trong release record thay vì giả định mọi runtime hiển thị cùng một định dạng.

## Vì sao pin digest vẫn cần kế hoạch cập nhật?

Pin digest giải quyết tính xác định của nội dung, không giải quyết việc nội dung có còn an toàn hay không.

Một image có thể được pin chính xác nhưng vẫn chứa:

- CVE mới được công bố sau ngày build.
- Package hệ điều hành đã lỗi thời.
- Runtime hoặc thư viện ứng dụng có lỗ hổng.
- Certificate hoặc CA bundle đã hết hạn.
- Toolchain build không còn được hỗ trợ.
- Cấu hình mặc định không còn phù hợp với chính sách bảo mật.

Nếu chỉ pin digest mà không theo dõi upstream, hệ thống có thể chạy một image cũ trong thời gian dài. Vì vậy, cần một vòng đời cập nhật có thời hạn và có người chịu trách nhiệm.

### Hai luồng công việc cần chạy song song

**Luồng triển khai:**

1. Chọn digest đã được review.
2. Build artifact từ nguồn và dependency đã kiểm soát.
3. Scan, test và phê duyệt.
4. Ký image và lưu provenance/SBOM theo chính sách.
5. Deploy đúng digest.
6. Ghi nhận digest thực tế và kết quả rollout.

**Luồng cập nhật:**

1. Theo dõi release/tag upstream và security advisory.
2. Phát hiện digest mới hoặc CVE ảnh hưởng đến image đang dùng.
3. Tạo thay đổi digest có kiểm soát.
4. Rebuild, scan và test lại.
5. Phê duyệt và triển khai digest mới.
6. Xác nhận rollout, giữ lại digest trước đó để rollback.

Luồng cập nhật không tự sửa deployment đang chạy. Nó tạo ứng viên mới để đi qua cùng các bước đánh giá và phát hành.

## Theo dõi bản vá và phát hiện digest mới

### Theo dõi tag upstream

Một tag release có thể trỏ sang digest mới sau khi nhà phát hành rebuild image để cập nhật package. Hệ thống theo dõi có thể định kỳ resolve tag thành digest và so sánh với digest đã pin.

Các công cụ có thể hỗ trợ:

- Renovate hoặc Dependabot với cấu hình hỗ trợ Docker image digest.
- Registry webhook hoặc API để nhận thông báo push.
- CI job định kỳ chạy docker buildx imagetools inspect.
- Công cụ kiểm kê image và scanner theo dõi CVE.
- Chính sách nội bộ ghi nhận ngày phát hành và ngày hết hạn của base image.

Không phải mọi công cụ update dependency đều tự hiểu policy digest của mọi registry. Cần kiểm tra cấu hình, phạm vi file và cách bot tạo pull request.

### Theo dõi CVE

Theo dõi digest mới là chưa đủ. Một CVE có thể được công bố sau khi image đã được phát hành. Scanner cần đối chiếu package trong image với cơ sở dữ liệu lỗ hổng được cập nhật.

Nguồn dữ liệu có thể gồm:

- Trivy, Grype hoặc scanner tương đương.
- Registry scanning và artifact security platform.
- Security advisory của nhà phát hành base image.
- SBOM để xác định package/version có trong artifact.
- VEX hoặc thông tin xác định một lỗ hổng có thực sự ảnh hưởng đến cách package được sử dụng hay không.

Kết quả scan phụ thuộc thời điểm cập nhật vulnerability database, distro package mapping và khả năng nhận diện package. Một báo cáo không có CVE không chứng minh image tuyệt đối an toàn.

### Đặt thời hạn cập nhật

Tổ chức nên đặt chính sách dựa trên mức độ rủi ro, chẳng hạn:

| Mức độ | Hành động gợi ý |
|---|---|
| CVE critical đang bị khai thác | Đánh giá ngay, tạo bản vá khẩn cấp và rút ngắn thời gian rollout |
| CVE critical/high có ảnh hưởng trực tiếp | Ưu tiên xử lý theo SLA bảo mật |
| CVE medium/low | Đưa vào chu kỳ cập nhật định kỳ và theo dõi ngoại lệ |
| Base image hết hỗ trợ | Lập kế hoạch chuyển sang release được hỗ trợ |
| Digest không còn trong registry | Khôi phục từ mirror/retention hoặc phát hành lại từ nguồn tin cậy |

Các mốc thời gian cụ thể cần do chính sách tổ chức xác định theo mức độ nghiêm trọng, khả năng khai thác và vai trò của workload. Không nên áp dụng một SLA duy nhất cho mọi image.

## Quy trình cập nhật digest có kiểm soát

### Bước 1: Ghi nhận digest đang triển khai

Lưu các thông tin:

- Repository và tag tham chiếu.
- Digest được pin.
- Platform hoặc index digest.
- Image source và registry.
- Thời điểm build/pull/deploy.
- SBOM, scan result, signature và provenance liên quan.
- Workload đang sử dụng image.

Ví dụ release record:

    service: api
    image: registry.example.com/team/api:2.4.1
    digest: sha256:<approved-digest-A>
    platform: linux/amd64
    deployedAt: 2026-12-01T10:00:00Z

Không dùng ví dụ placeholder này làm dữ liệu triển khai thật. Cần ghi digest thực tế do registry trả về.

### Bước 2: Phát hiện release hoặc bản vá mới

Resolve tag upstream:

    docker buildx imagetools inspect alpine:3.21

So sánh digest và platform descriptors với release record. Nếu tag không đổi nhưng digest đã thay đổi, điều tra lý do nhà phát hành rebuild hoặc di chuyển tag.

Nếu scanner phát hiện CVE trên digest đang dùng, xác định package bị ảnh hưởng, phiên bản đã vá và release base image có chứa bản sửa.

### Bước 3: Xác minh image mới

Lấy digest mới từ registry tin cậy. Kiểm tra:

- Repository có đúng publisher/namespace không.
- Tag có thuộc release channel được chấp thuận không.
- Digest là index hay platform manifest.
- Platform cần triển khai có descriptor tương ứng không.
- Chữ ký và provenance có hợp lệ theo trust policy không.
- SBOM và scan result có phản ánh đúng digest mới không.

Digest chỉ bảo đảm định danh nội dung; nó không thay thế kiểm tra publisher hoặc chữ ký.

### Bước 4: Cập nhật Dockerfile hoặc deployment manifest

Ví dụ thay:

    FROM alpine:3.21@sha256:<digest-A>

bằng:

    FROM alpine:3.21@sha256:<digest-B>

Nếu image được deploy trực tiếp:

    image: registry.example.com/team/api:2.4.2@sha256:<digest-B>

Mỗi thay đổi nên nằm trong pull request có thông tin digest cũ/mới, release tag, lý do cập nhật, CVE liên quan và kết quả kiểm tra.

### Bước 5: Rebuild image ứng dụng

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --tag registry.example.com/team/api:2.4.2 \
      --push .

Build cần dùng Dockerfile đã cập nhật digest. Nếu build cache khiến một bước không được thực hiện lại, kiểm tra cache key và input dependency. Việc thay digest trong FROM thường làm thay đổi input của stage, nhưng package repository hoặc remote dependency khác vẫn cần được khóa và quản lý riêng.

Không đồng nhất --no-cache với việc cập nhật base image. --no-cache buộc build lại các bước, nhưng nếu FROM vẫn pin digest cũ thì base image vẫn là nội dung cũ.

### Bước 6: Scan, test và tạo metadata

Trước khi phê duyệt:

- Scan image mới và so sánh CVE với bản trước.
- Kiểm tra SBOM có chứa package/version dự kiến.
- Chạy unit, integration và smoke test.
- Kiểm tra tương thích ABI, cấu hình và hành vi ứng dụng.
- Tạo provenance cho build nếu pipeline hỗ trợ.
- Ký artifact và xác minh chữ ký theo policy.
- Lưu kết quả gắn với digest mới.

Không chỉ scan tag vì tag có thể thay đổi. Kết quả kiểm tra cần gắn với digest cụ thể đã được kiểm tra.

### Bước 7: Triển khai theo giai đoạn

Có thể triển khai theo thứ tự:

1. Development hoặc môi trường thử nghiệm.
2. Staging với dữ liệu và traffic gần production.
3. Canary hoặc một phần replica production.
4. Mở rộng dần sau khi theo dõi metrics và error rate.
5. Hoàn tất rollout và ghi nhận digest mới.

Theo dõi startup failure, readiness/liveness, latency, error rate, restart count, resource usage và log ứng dụng.

### Bước 8: Xác nhận image thực tế

Sau deploy, xác minh manifest đang khai báo digest mới và runtime đang chạy đúng artifact. Với Kubernetes, đối chiếu image trong Pod template và imageID của container status. Với Docker, kiểm tra image reference của container và RepoDigests của image local.

Ghi lại thời điểm rollout và digest thực tế. Không chỉ dựa vào tag hiển thị trong dashboard.

## Rollback và quản lý digest cũ

### Giữ lại bản đã phê duyệt trước đó

Rollback nhanh nhất khi release record lưu digest trước đó và registry còn giữ artifact. Ví dụ:

    current: registry.example.com/team/api@sha256:<digest-B>
    previous: registry.example.com/team/api@sha256:<digest-A>

Nếu digest B gây regression, có thể đưa deployment về digest A sau khi đánh giá rủi ro. Rollback image không tự khôi phục schema database hoặc dữ liệu đã biến đổi, nên cần kiểm tra tương thích migration.

### Registry retention và mirror

Một digest chỉ có thể được pull nếu registry còn lưu manifest và các blob liên quan. Chính sách garbage collection, xóa tag hoặc retention có thể làm artifact cũ không còn khả dụng tùy registry.

Nên:

- Giữ image của các release còn trong thời hạn rollback.
- Dùng registry retention policy theo môi trường.
- Mirror artifact quan trọng sang registry dự phòng khi cần.
- Lưu SBOM, chữ ký và provenance cùng release record.
- Kiểm tra định kỳ khả năng pull lại digest cũ.

Không nên xóa tag cũ hoặc chạy cleanup ngay sau rollout nếu tổ chức cần rollback.

### Khi nào không nên rollback?

Nếu digest cũ có CVE đang bị khai thác hoặc credential bị lộ, rollback có thể khôi phục một rủi ro đã biết. Khi đó cần ưu tiên hotfix hoặc một digest khác đã được vá, thay vì quay lại image dễ bị khai thác.

Rollback là cơ chế khôi phục dịch vụ, nhưng quyết định phải xét cả trạng thái bảo mật và tương thích dữ liệu.

## Multi-platform và digest pinning

Với image đa nền tảng, một tag có thể trỏ đến index chứa nhiều manifest. Khi pin index digest, runtime trên amd64 và arm64 có thể chọn manifest khác nhau theo platform nhưng cùng được xác định bởi index.

Kiểm tra:

    docker buildx imagetools inspect registry.example.com/team/api:2.4.2

Kết quả có thể liệt kê:

    linux/amd64    sha256:<amd64-manifest>
    linux/arm64    sha256:<arm64-manifest>

Cần ghi rõ đang pin digest của index hay platform manifest. Nếu một cluster có node nhiều kiến trúc, pin index thường thuận tiện để cùng một deployment reference hoạt động trên các platform được index công bố.

Nếu pin platform manifest riêng, hãy đặt node selector hoặc platform constraint phù hợp. Nếu không, runtime có thể không tìm thấy manifest cho kiến trúc node.

Khi cập nhật bản vá, kiểm tra tất cả platform được hỗ trợ đã có manifest mới. Không để amd64 được cập nhật trong khi arm64 vẫn trỏ tới bản cũ mà không có chủ đích.

## Những lớp kiểm soát bổ sung trong chuỗi cung ứng

Digest pinning là một thành phần của chuỗi cung ứng phần mềm.

### SBOM

Software Bill of Materials liệt kê package và thành phần có trong image. SBOM gắn với digest giúp xác định chính xác artifact nào chứa package có CVE.

Khi digest thay đổi, cần tạo hoặc cập nhật SBOM cho artifact mới. Không dùng SBOM của digest cũ để kết luận về image mới.

### Chữ ký image

Chữ ký xác nhận artifact được ký bởi danh tính được tin cậy theo policy. Công cụ như Cosign có thể ký image theo digest:

    cosign sign registry.example.com/team/api@sha256:<digest>

Khi xác minh, dùng cùng digest và trust identity được tổ chức cho phép. Một digest hợp lệ không tự chứng minh chữ ký hợp lệ; chữ ký hợp lệ cũng cần kiểm tra đúng issuer, subject và policy.

### Provenance và build attestation

Provenance mô tả nguồn code, quy trình build, builder và input. Attestation cần được gắn với artifact digest để người tiêu thụ có thể kiểm tra nguồn gốc của đúng image đang deploy.

Khi cập nhật base digest, provenance mới cần phản ánh input base image mới. Không tái sử dụng provenance của release cũ cho artifact mới.

### Policy admission

Trong Kubernetes, admission policy có thể yêu cầu image được tham chiếu bằng digest, chữ ký hợp lệ hoặc provenance đáp ứng tiêu chí. Policy cần có cơ chế exception rõ ràng cho workload legacy và quy trình cập nhật để tránh chặn bản vá khẩn cấp ngoài dự kiến.

## Tự động hóa cập nhật nhưng vẫn giữ kiểm soát

Có thể tự động phát hiện digest mới và mở pull request, nhưng không nhất thiết tự động deploy mọi digest vừa xuất hiện.

Một pipeline cập nhật có thể:

1. Đọc danh sách base image và image runtime đang pin.
2. Resolve tag upstream thành digest hiện tại.
3. So sánh với digest trong source control.
4. Kiểm tra release note và security advisory.
5. Mở pull request cập nhật digest.
6. Chạy build, scan, test và policy check.
7. Yêu cầu reviewer phê duyệt.
8. Merge và deploy theo pipeline chuẩn.

Các công cụ dependency update có thể tạo pull request định kỳ. Với image security, cần cấu hình để bot không tự ý thay đổi registry, repository hoặc platform ngoài allowlist.

### Cập nhật định kỳ và cập nhật khẩn cấp

Cập nhật định kỳ giúp gom các thay đổi package và giảm số lần rollout. Cập nhật khẩn cấp cần luồng ưu tiên riêng khi có CVE critical, exploit đang hoạt động hoặc advisory từ nhà phát hành.

Một chính sách thực tế có thể gồm:

- Quét image đã triển khai hằng ngày hoặc theo tần suất phù hợp.
- Kiểm tra release base image theo lịch.
- Tạo PR tự động khi digest thay đổi.
- Có SLA theo mức độ rủi ro.
- Cho phép hotfix với review rút gọn nhưng vẫn lưu bằng chứng.
- Theo dõi image hết hỗ trợ và thời hạn ngoại lệ.

Tần suất và SLA cần phù hợp với workload, khả năng vận hành và chính sách bảo mật của tổ chức.

## Bài thực hành: cập nhật digest của base image

Mục tiêu là quan sát digest của tag, ghim digest vào Dockerfile, rồi cập nhật sang digest mới sau khi có release đã vá.

### Bước 1: Xem manifest của tag

Chạy:

    docker buildx imagetools inspect alpine:3.21

Ghi lại digest index và các platform manifest. Không dùng giá trị minh họa từ tài liệu làm digest thật.

### Bước 2: Ghim digest hiện tại

Trong Dockerfile:

    FROM alpine:3.21@sha256:<digest-A>
    RUN apk add --no-cache ca-certificates
    CMD ["sh"]

Thay placeholder bằng digest lấy từ registry và đã được chấp thuận.

### Bước 3: Build image thử nghiệm

    docker build -t local/alpine-lab:1 .

Kiểm tra base image và artifact theo quy trình lab. Nếu build cần package mới nhất, lưu ý rằng package repository vẫn có thể thay đổi độc lập với digest base image.

### Bước 4: Giả lập cập nhật upstream

Khi nhà phát hành công bố digest mới, chạy lại:

    docker buildx imagetools inspect alpine:3.21

So sánh digest hiện tại với digest A đã ghi nhận. Trong lab, không cần chờ tag thực tế thay đổi; có thể dùng hai digest release đã được xác minh từ registry.

### Bước 5: Cập nhật Dockerfile

Thay digest A bằng digest B:

    FROM alpine:3.21@sha256:<digest-B>

Tạo pull request nêu rõ lý do, tag, digest cũ/mới và advisory liên quan nếu có.

### Bước 6: Build, scan và test lại

    docker build -t local/alpine-lab:2 .

Chạy scanner trên image mới, kiểm tra package và chạy test ứng dụng. Lưu kết quả scan gắn với digest của artifact vừa build.

### Bước 7: Ghi nhận và triển khai

Khi được phê duyệt, cập nhật digest của image ứng dụng trong Compose hoặc Kubernetes manifest. Triển khai theo từng giai đoạn và ghi lại digest thực tế.

### Bước 8: Giữ đường rollback

Giữ artifact digest A trong registry theo retention policy cho đến khi hết thời hạn rollback và xác nhận release B ổn định. Không xóa artifact cũ chỉ vì tag đã chuyển sang release mới.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Pin digest đồng nghĩa image luôn an toàn | Digest chỉ định danh nội dung; image vẫn có thể chứa CVE |
| Pin digest tự nhận bản vá mới | Digest cũ vẫn giữ nguyên; phải cập nhật sang digest mới |
| Tag phiên bản như 2.4.1 luôn bất biến | Registry hoặc publisher có thể cho phép di chuyển tag |
| latest luôn là bản mới nhất và ổn định | latest chỉ là tag thông thường, không phải policy cập nhật |
| Image ID bằng manifest digest | Image ID thường nhận diện config; manifest/index digest là đối tượng khác |
| Mọi digest sha256 đều giống nhau | Digest có thể thuộc index, manifest, config hoặc layer |
| Ghim index digest và platform digest là một | Index chứa các manifest theo platform; platform digest chỉ một manifest |
| --no-cache tự cập nhật base image đã pin | Build lại không thay digest trong FROM |
| Pull tag mới tự thay image trong container đang chạy | Container hiện tại không tự thay nội dung; cần cập nhật và rollout |
| Có digest là đã xác minh publisher | Cần chữ ký, provenance và trust policy riêng |
| Có scan pass là image không có lỗ hổng | Scanner phụ thuộc dữ liệu, khả năng nhận diện và thời điểm quét |
| Có thể xóa digest cũ ngay sau deploy | Cần retention để rollback và điều tra |

## Ghi nhớ

Tag giúp chọn release dễ đọc nhưng có thể được registry di chuyển. Digest nhận diện nội dung manifest hoặc index cụ thể, nên pin digest giúp build và deploy lặp lại đúng artifact đã kiểm thử. Cần phân biệt index digest, platform manifest digest, image config ID và layer digest; với image đa nền tảng, xác định rõ phạm vi platform trước khi pin.

Digest pinning không tự cập nhật bản vá. Khi upstream phát hành image mới hoặc scanner phát hiện CVE, hãy resolve digest mới, xác minh nguồn, cập nhật Dockerfile/Compose/Kubernetes manifest qua thay đổi có review, rebuild, scan, test, ký và triển khai theo giai đoạn. Gắn SBOM, provenance và kết quả kiểm tra với digest cụ thể.

Ghi lại digest trước và sau rollout, giữ artifact cũ theo retention policy và kiểm tra khả năng rollback. Nếu digest cũ có lỗ hổng nghiêm trọng, cân nhắc hotfix thay vì quay lại nội dung đã biết là rủi ro. Mục tiêu là triển khai đúng nội dung đã duyệt trong từng release và có lịch cập nhật chủ động để image không trở nên lỗi thời.
