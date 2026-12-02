# Kéo image bằng tag và xác minh image đã chọn

## Bối cảnh và mục tiêu

Container image thường được phân phối qua registry. Một image có thể được gắn nhiều tag để người dùng chọn phiên bản, ví dụ một tag theo phiên bản phát hành, một tag theo nhánh ổn định hoặc tag latest. Khi triển khai, việc chỉ nhìn thấy tên repository và tag chưa đủ để chứng minh máy đã tải đúng nội dung mong muốn, vì tag có thể được cập nhật để trỏ sang image khác.

Quy trình đáng tin cậy cần tách thành ba việc:

1. **Chọn tham chiếu:** xác định registry, repository, tag hoặc digest, và nền tảng CPU/OS cần dùng.
2. **Kéo image:** tải nội dung image từ registry về local image store.
3. **Xác minh:** kiểm tra digest, image ID, OS, architecture, tag và nguồn phát hành để xác nhận image thực tế khớp với lựa chọn.

Tag giúp con người chọn phiên bản dễ đọc, còn digest định danh nội dung cụ thể. Khi cần xác nhận chính xác image đã chọn, digest và metadata image quan trọng hơn việc chỉ nhìn tag trong lệnh pull.

Bài học thuộc chương **Registry và phân phối image có kiểm soát** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Đọc cấu trúc image reference gồm registry, namespace, repository và tag.
- Kéo image theo tag bằng Docker hoặc Podman.
- Hiểu tag có thể thay đổi và vì sao tag latest không tự bảo đảm image mới nhất tại mọi thời điểm.
- Phân biệt tag, manifest digest, platform manifest digest và image ID.
- Kiểm tra RepoDigests, image ID, OS, architecture và metadata sau khi pull.
- Hiểu multi-platform image và cách chọn platform khi kéo image.
- So sánh thông tin local image với manifest trên registry.
- Xác minh digest mong đợi từ nguồn phát hành đáng tin cậy.
- Nhận biết giới hạn của việc kiểm tra metadata và vai trò của chữ ký image.

## Cấu trúc image reference

Một image reference thường có dạng:

    [REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG]
    [REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY@sha256:DIGEST

Ví dụ:

    nginx:1.27
    docker.io/library/nginx:1.27
    ghcr.io/acme/payments-api:2.4.1
    registry.example.com:5000/platform/worker:2026.12
    registry.example.com/platform/worker@sha256:0123456789abcdef...

Các thành phần:

- **Registry host:** máy chủ registry, ví dụ docker.io hoặc ghcr.io. Nếu không ghi registry, Docker thường mặc định dùng Docker Hub.
- **Namespace:** nhóm hoặc tài khoản chứa repository. Với Docker Hub, namespace library được dùng cho các official image như nginx.
- **Repository:** tên image trong registry.
- **Tag:** nhãn dễ đọc gắn với một phiên bản hoặc dòng phát hành, ví dụ 1.27, 2.4.1, stable hoặc latest.
- **Digest:** mã băm nội dung, thường có dạng thuật toán và giá trị sha256. Digest định danh manifest hoặc nội dung được tham chiếu, tùy loại digest.

Không nên nhầm tên image với tên container. Image reference dùng để tải hoặc tạo container; tên container được đặt khi tạo container, ví dụ qua --name.

### Tag mặc định và tag latest

Nếu bỏ tag khỏi image reference, Docker thường dùng tag latest theo quy ước CLI:

    docker pull nginx

Lệnh này tương đương việc yêu cầu tham chiếu nginx:latest trên registry mặc định. Điều đó không có nghĩa Docker tự tìm phiên bản mới nhất theo số phiên bản hoặc tự cập nhật image định kỳ.

Tag latest chỉ là một tên tag do publisher quản lý. Publisher có thể trỏ latest đến phiên bản mới, giữ nguyên nó trong thời gian dài hoặc không phát hành tag này. Không nên suy ra latest luôn mới nhất về bảo mật, mới nhất theo semantic version hoặc phù hợp production.

Để triển khai có kiểm soát, nên chọn tag phiên bản rõ ràng và ghi nhận digest tương ứng. Nếu chính sách yêu cầu độ tái lập cao, có thể pin trực tiếp digest.

## Kéo image theo tag

### Dùng Docker pull

Cú pháp cơ bản:

    docker pull IMAGE[:TAG]

Ví dụ kéo một image theo tag:

    docker pull nginx:1.27

Kéo từ registry cụ thể:

    docker pull ghcr.io/acme/payments-api:2.4.1

Kéo từ registry nội bộ có port:

    docker pull registry.example.com:5000/platform/worker:2026.12

Docker liên hệ registry, xác định manifest phù hợp, tải các layer cần thiết và lưu image vào local image store. Các layer đã có sẵn có thể được tái sử dụng theo digest, nên số byte tải thực tế có thể ít hơn tổng kích thước image.

Khi pull thành công, CLI thường hiển thị trạng thái tải hoặc xác nhận layer đã tồn tại, cùng digest của nội dung được lấy. Hãy lưu thông tin digest và tiếp tục kiểm tra local image.

### Dùng Podman pull

Podman có lệnh tương tự:

    podman pull docker.io/library/nginx:1.27

Với registry riêng:

    podman pull registry.example.com/platform/worker:2026.12

Podman có thể sử dụng storage riêng của user khi chạy rootless hoặc storage của hệ thống khi chạy rootful. Vì vậy, image đã pull trong phiên rootless không nhất thiết xuất hiện trong danh sách image của phiên rootful và ngược lại.

### Xác thực với registry riêng

Registry có thể yêu cầu đăng nhập. Dùng:

    docker login registry.example.com

Docker lưu thông tin xác thực qua credential helper hoặc cơ chế cấu hình tương ứng. Không đưa mật khẩu trực tiếp vào Dockerfile, command history hoặc script build.

Trong CI, nên dùng secret store của hệ thống CI và phương thức đăng nhập an toàn. Ví dụ với token được cấp qua biến môi trường:

    printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
      --username "$REGISTRY_USER" \
      --password-stdin

Tên biến chỉ là ví dụ; token cần được cấp quyền tối thiểu để pull repository cần thiết. Không ghi token ra log và không dùng cùng một credential quản trị cho mọi pipeline.

Với Podman:

    podman login registry.example.com

Có thể dùng --password-stdin trong môi trường tự động hóa nếu phiên bản và cấu hình hỗ trợ.

### Pull lại cùng một tag

Có thể chạy pull lần nữa:

    docker pull nginx:1.27

Nếu registry đã cập nhật tag để trỏ đến digest khác, Docker có thể tải nội dung mới và cập nhật tag local. Nếu tag vẫn trỏ đến cùng digest, phần lớn layer đã có sẽ được tái sử dụng.

Một container đã được tạo từ image trước đó không tự thay đổi filesystem khi tag local được cập nhật. Container hiện có gắn với image ID mà nó được tạo từ đó. Muốn dùng nội dung mới, cần tạo container mới từ image đã pull.

## Tag có thể thay đổi, digest định danh nội dung

### Vì sao tag không phải bằng chứng duy nhất?

Tag là tên tham chiếu do registry quản lý. Một tag như stable hoặc 2.4.1 có thể được di chuyển sang manifest khác nếu publisher cập nhật repository. Vì vậy, hai máy pull cùng một tag ở hai thời điểm khác nhau có thể nhận nội dung khác nhau.

Ví dụ:

    Thời điểm A:
    acme/api:stable -> sha256:aaaa...

    Thời điểm B:
    acme/api:stable -> sha256:bbbb...

Tên tag vẫn là stable nhưng nội dung manifest đã thay đổi. Đây có thể là cập nhật có chủ đích của publisher, nhưng pipeline cần ghi nhận digest để biết chính xác đã nhận nội dung nào.

### Digest là gì?

Digest là định danh dựa trên nội dung. Với OCI/Docker registry, manifest thường được định danh bằng digest SHA-256. Một image reference có thể dùng digest:

    docker pull ghcr.io/acme/payments-api@sha256:0123456789abcdef...

Digest không tự thay đổi khi tag được cập nhật. Nếu digest được lấy từ một nguồn phát hành đáng tin cậy và được kiểm tra đúng loại manifest, nó giúp xác định chính xác nội dung được yêu cầu.

Digest bảo đảm tính toàn vẹn theo nội dung được băm, nhưng bản thân digest không chứng minh ai đã phát hành image. Để xác minh nguồn gốc, cần thêm chữ ký, provenance hoặc cơ chế trust phù hợp.

### Tag và digest có thể dùng cùng nhau

Có thể tham chiếu cả tag và digest:

    ghcr.io/acme/payments-api:2.4.1@sha256:0123456789abcdef...

Tag cung cấp nhãn dễ đọc; digest xác định nội dung cụ thể được yêu cầu. Khi digest được chỉ định, nội dung được giải quyết theo digest, không phụ thuộc tag sau này trỏ đến đâu.

Một quy trình phát hành có thể ghi cả tag và digest trong release metadata để con người dễ nhận diện mà pipeline vẫn pin đúng nội dung.

## Phân biệt manifest digest và image ID

Đây là điểm quan trọng khi xác minh image đã pull.

### Manifest digest

Registry phân phối manifest mô tả config và các layer của image. Manifest digest là digest của nội dung manifest. Với image đa nền tảng, tag có thể trỏ đến một image index (manifest list), trong đó chứa manifest riêng cho từng platform.

Manifest digest thường xuất hiện trong output pull hoặc trong RepoDigests của image local, tùy engine và đường phân phối.

### Image ID

Docker image ID thường là digest của image configuration object. Config object chứa thông tin như environment, command mặc định, user, working directory và danh sách diff IDs của các layer.

Image ID không đồng nghĩa với manifest digest. Cùng một config và layer content có thể được đóng gói trong manifest khác nhau hoặc được tham chiếu qua nhiều repository/tag. Vì vậy, không so sánh image ID với digest manifest rồi kết luận chúng phải giống nhau.

### Bảng phân biệt

| Giá trị | Định danh điều gì? | Dùng để làm gì? |
|---|---|---|
| Tag | Tên tham chiếu do registry quản lý | Chọn phiên bản dễ đọc |
| Manifest digest | Nội dung manifest hoặc index | Pin và kiểm tra nội dung được registry phân phối |
| Platform manifest digest | Manifest cho một OS/architecture cụ thể | Xác định image cho một platform |
| Image ID | Image config object trong local store | Nhận diện image local và so sánh cấu hình |
| Layer digest | Blob/layer content | Xác định và tái sử dụng từng lớp filesystem |

Khi cần xác minh đúng image được phát hành, ưu tiên so sánh digest với digest được công bố đáng tin cậy. Image ID hữu ích để xác nhận container dùng image local nào, nhưng không thay thế việc xác minh registry manifest.

## Kiểm tra image sau khi pull

### Liệt kê image và digest

Docker:

    docker image ls --digests

Lệnh này liệt kê repository, tag, image ID và digest nếu có thông tin tương ứng trong local store. Một image có thể có nhiều tag cùng trỏ đến một image ID.

Podman:

    podman images --digests

Kết quả giúp kiểm tra image đã xuất hiện trong storage của user hoặc hệ thống hiện tại hay chưa.

### Xem chi tiết image

Docker:

    docker image inspect nginx:1.27

Để xem một số trường quan trọng:

    docker image inspect --format '{{.Id}}' nginx:1.27
    docker image inspect --format '{{.Os}}/{{.Architecture}}' nginx:1.27
    docker image inspect --format '{{json .RepoTags}}' nginx:1.27
    docker image inspect --format '{{json .RepoDigests}}' nginx:1.27

Các trường thường cần quan tâm:

- Id: image ID của config object.
- RepoTags: các repository/tag đang gắn với image local.
- RepoDigests: các repository digest được ghi nhận cho image.
- Os: hệ điều hành mục tiêu của image.
- Architecture: kiến trúc CPU mục tiêu.
- Config.User: user mặc định trong image.
- Config.Entrypoint và Config.Cmd: lệnh khởi chạy mặc định.
- Created: thời điểm tạo metadata image, không phải bằng chứng duy nhất về thời điểm pull.

Podman:

    podman image inspect nginx:1.27

Cấu trúc output có thể khác giữa engine và phiên bản. Hãy kiểm tra trường tương ứng thay vì giả định mọi template format của Docker đều hoạt động giống hệt Podman.

### Đọc RepoDigests

RepoDigests cho biết digest của image gắn với repository reference trong local metadata. Có thể xem bằng:

    docker image inspect --format '{{json .RepoDigests}}' nginx:1.27

Nếu RepoDigests rỗng, image có thể được build cục bộ, load từ archive hoặc được lưu theo cách không giữ repository digest. Điều đó không tự chứng minh image sai, nhưng không đủ để xác nhận nguồn registry chỉ bằng trường này.

Nếu danh sách có nhiều repository digest, hãy xác định đúng registry/repository cần đối chiếu. Không lấy digest bất kỳ trong danh sách để so với digest mong đợi từ một repository khác.

### Kiểm tra image mà container đang dùng

Sau khi tạo container:

    docker create --name api-check ghcr.io/acme/payments-api:2.4.1
    docker inspect --format '{{.Image}}' api-check

Trường Image của container cho biết image ID mà container được tạo từ đó. Có thể so sánh với:

    docker image inspect --format '{{.Id}}' ghcr.io/acme/payments-api:2.4.1

Nếu tag local được cập nhật sau đó, container đã tạo vẫn giữ tham chiếu đến image ID cũ. Đây là lý do cần xác minh image trước khi tạo container và ghi lại image ID/digest trong quy trình triển khai.

Dọn container kiểm tra:

    docker rm api-check

## Kiểm tra manifest trên registry

### Dùng Buildx imagetools

Docker Buildx có thể xem manifest của image từ registry:

    docker buildx imagetools inspect nginx:1.27

Output có thể cho biết digest và danh sách platform như linux/amd64, linux/arm64 hoặc các biến thể khác. Đây là cách hữu ích để kiểm tra nội dung registry mà không chỉ dựa vào metadata local.

Với registry riêng:

    docker buildx imagetools inspect registry.example.com/platform/worker:2026.12

Thông tin manifest giúp xác nhận tag đang trỏ đến digest nào và platform nào được publisher phát hành.

### Dùng docker manifest inspect

Một số môi trường dùng:

    docker manifest inspect nginx:1.27

Lệnh hiển thị manifest hoặc manifest list. Tùy phiên bản Docker và registry, output có thể khác. Với workflow BuildKit hiện đại, Buildx imagetools thường là lựa chọn tiện dụng để xem manifest từ registry.

### So sánh digest với thông tin phát hành

Một quy trình xác minh có thể thực hiện:

1. Lấy digest mong đợi từ release metadata, registry UI/API hoặc kênh phát hành đã được xác thực.
2. Kiểm tra repository và tag có đúng không.
3. Xem manifest từ registry và xác định digest tương ứng.
4. Pull image.
5. Kiểm tra RepoDigests và image metadata local.
6. Đối chiếu digest đúng cấp: index digest với index digest, hoặc platform manifest digest với platform manifest digest.
7. Ghi nhận image ID, digest, platform và thời điểm pull trong deployment record.

Không nên so sánh digest của manifest list với digest của manifest platform rồi coi khác nhau là lỗi. Đây là hai object khác nhau trong chuỗi phân phối multi-platform.

## Image đa nền tảng và lựa chọn platform

### Manifest list hoặc image index

Một tag có thể trỏ đến một image index chứa nhiều manifest cho các platform khác nhau. Ví dụ cùng một tag có thể cung cấp:

- linux/amd64
- linux/arm64
- linux/arm/v7
- windows/amd64

Khi pull, engine chọn manifest phù hợp với platform mặc định của host hoặc platform được chỉ định. Vì vậy, hai máy có kiến trúc khác nhau có thể pull cùng tag nhưng nhận manifest platform khác nhau.

### Chỉ định platform khi pull

Docker hỗ trợ chỉ định platform:

    docker pull --platform linux/amd64 nginx:1.27

Ví dụ trên yêu cầu image cho Linux x86-64. Với máy ARM, có thể chọn:

    docker pull --platform linux/arm64 nginx:1.27

Podman cũng hỗ trợ lựa chọn platform trong các phiên bản hiện đại:

    podman pull --platform linux/amd64 nginx:1.27

Kiểm tra tài liệu và phiên bản engine thực tế vì các tùy chọn platform có thể khác nhau theo môi trường.

### Xác minh platform sau khi pull

Docker:

    docker image inspect --format '{{.Os}}/{{.Architecture}}' nginx:1.27

Kết quả cần phù hợp với platform đã chọn. Nếu chạy image sai kiến trúc, có thể gặp lỗi exec format error hoặc cần cơ chế emulation phù hợp.

Kiểm tra manifest index:

    docker buildx imagetools inspect nginx:1.27

Đối chiếu platform list với OS/architecture của image local. Đừng chỉ dựa vào tag vì tag không nhất thiết biểu thị platform.

### Digest index và digest platform

Với multi-platform image:

    Tag
     |
     v
    Image index / manifest list
       |
       +--> linux/amd64 manifest
       |
       +--> linux/arm64 manifest
       |
       +--> windows/amd64 manifest

Digest của index xác định tập hợp tham chiếu platform. Digest của từng manifest xác định image cụ thể cho platform đó. Khi pin digest, cần biết mình đang pin index hay manifest platform để bảo đảm mục tiêu triển khai.

## Xác minh nguồn gốc và tính toàn vẹn

### Digest xác nhận nội dung, không tự xác nhận publisher

Nếu một digest khớp với digest được cung cấp qua kênh tin cậy, có thể xác nhận nội dung được kéo khớp với giá trị mong đợi. Nhưng nếu kẻ tấn công thay cả image lẫn thông tin digest trên cùng một kênh không đáng tin, phép so sánh không chứng minh publisher hợp lệ.

Vì vậy, digest cần được lấy từ nguồn có xác thực, chẳng hạn release metadata được ký, registry có kiểm soát truy cập hoặc hệ thống artifact nội bộ.

### Chữ ký image

Một số tổ chức dùng công cụ ký image như Cosign để xác minh publisher hoặc workflow phát hành. Ví dụ minh họa khi đã có public key đáng tin cậy:

    cosign verify --key cosign.pub \
      registry.example.com/platform/worker@sha256:...

Lệnh cần digest chính xác và public key được phân phối qua kênh đáng tin cậy. Với keyless signing, chính sách xác minh cần ràng buộc certificate identity và OIDC issuer theo tổ chức phát hành.

Chữ ký xác minh quan hệ giữa artifact và danh tính ký theo chính sách. Nó bổ sung cho digest, không thay thế việc chọn đúng repository, tag, platform và digest.

### Không chạy image chỉ để kiểm tra metadata

Pull image chỉ tải nội dung về local store; nó không cần khởi chạy tiến trình trong image. Có thể inspect metadata mà không chạy container:

    docker image inspect registry.example.com/platform/worker:2026.12

Chỉ chạy image sau khi đã kiểm tra nguồn và nội dung theo yêu cầu bảo mật. Không nên dùng lệnh run như cách duy nhất để xác minh image đã pull đúng.

## Quy trình pull và xác minh có kiểm soát

Một quy trình thực hành cho môi trường nhóm có thể gồm:

1. **Chọn nguồn:** xác định registry host và repository chính xác.
2. **Chọn tag:** dùng tag phát hành rõ ràng thay vì dựa vào latest nếu cần kiểm soát phiên bản.
3. **Xác định platform:** chọn OS/architecture phù hợp với node triển khai.
4. **Lấy digest mong đợi:** dùng release metadata hoặc kênh tin cậy; ghi rõ đó là index hay platform manifest.
5. **Đăng nhập nếu cần:** sử dụng credential có quyền pull tối thiểu và tránh lộ token.
6. **Pull image:** chỉ định tag hoặc digest cùng platform nếu cần.
7. **Inspect local image:** kiểm tra RepoTags, RepoDigests, image ID, OS, architecture và metadata liên quan.
8. **Kiểm tra manifest:** dùng Buildx imagetools inspect để xác nhận tag và platform trên registry.
9. **Xác minh trust:** kiểm tra signature/provenance nếu chính sách yêu cầu.
10. **Ghi nhận artifact:** lưu repository, tag, digest, image ID, platform và thời điểm pull.
11. **Tạo container hoặc triển khai:** tham chiếu image đã xác minh, ưu tiên digest trong môi trường cần pin chính xác.

Nếu digest hoặc platform không khớp, dừng triển khai và điều tra nguồn image, tag, architecture hoặc quá trình mirror. Không tự động thay bằng một tag khác chỉ vì image đó pull thành công.

## Tích hợp với Kubernetes

Kubernetes khai báo image trong Pod spec:

    spec:
      containers:
        - name: api
          image: ghcr.io/acme/payments-api:2.4.1
          imagePullPolicy: IfNotPresent

Các pull policy phổ biến:

| Policy | Hành vi khái quát |
|---|---|
| Always | Kubelet yêu cầu container runtime kiểm tra image reference với registry khi cần khởi chạy; các layer đã có vẫn có thể được tái sử dụng theo digest |
| IfNotPresent | Chỉ pull khi image chưa có local theo quy tắc runtime |
| Never | Không pull; yêu cầu image đã có sẵn trên node |

Kubernetes có quy tắc mặc định imagePullPolicy phụ thuộc cách image tag được khai báo khi Pod object được tạo. Không nên dựa vào việc đổi tag trong spec sau đó để giả định policy đã tự thay đổi; hãy khai báo rõ policy trong manifest khi cần hành vi xác định.

Với workload production, pin digest giúp các node sử dụng cùng nội dung image:

    image: ghcr.io/acme/payments-api@sha256:0123456789abcdef...

Nếu dùng private registry, cấu hình imagePullSecrets hoặc credential provider theo chính sách cluster. Không đặt token registry trực tiếp trong Dockerfile hoặc image.

Kubernetes status có thể hiển thị image được yêu cầu và imageID mà runtime báo cáo. Có thể kiểm tra:

    kubectl describe pod api-pod
    kubectl get pod api-pod -o jsonpath='{.status.containerStatuses[*].imageID}'

ImageID trong status có định dạng phụ thuộc container runtime và registry; hãy đối chiếu đúng digest và platform thay vì giả định chuỗi này luôn giống image ID local của Docker.

## Bài thực hành tổng hợp

Mục tiêu là pull một image theo tag, xem digest và image ID, kiểm tra platform, rồi so sánh tag với digest.

### Bước 1: Pull image theo tag

    docker pull alpine:3.20

Quan sát output, ghi lại digest mà Docker hiển thị và các layer được tải hoặc đã có sẵn.

### Bước 2: Kiểm tra local metadata

    docker image ls --digests alpine
    docker image inspect alpine:3.20
    docker image inspect --format '{{.Id}}' alpine:3.20
    docker image inspect --format '{{.Os}}/{{.Architecture}}' alpine:3.20
    docker image inspect --format '{{json .RepoDigests}}' alpine:3.20

Ghi lại tag, RepoDigests, image ID và platform. Nhận xét vì sao image ID không nhất thiết bằng manifest digest.

### Bước 3: Xem manifest trên registry

    docker buildx imagetools inspect alpine:3.20

Quan sát tag đang trỏ đến digest nào và danh sách platform. So sánh với platform local sau khi pull.

### Bước 4: Pull theo platform cụ thể

    docker pull --platform linux/amd64 alpine:3.20

Kiểm tra lại:

    docker image inspect --format '{{.Os}}/{{.Architecture}}' alpine:3.20

Trên máy không phải amd64, thao tác pull theo platform có thể thay đổi image được gắn với tag local. Hãy ghi nhận platform trước và sau để hiểu vì sao cùng tag có thể đại diện cho manifest platform khác nhau.

### Bước 5: Pull theo digest

Lấy digest phù hợp từ output pull hoặc manifest đã kiểm tra. Sau đó dùng tham chiếu dạng:

    docker pull alpine@sha256:<digest-da-xac-minh>

Thay placeholder bằng digest thực tế từ môi trường thực hành. Kiểm tra RepoDigests và image metadata để xác nhận nội dung được kéo theo digest.

### Bước 6: Tạo container và xác minh image ID

    docker create --name alpine-check alpine:3.20
    docker inspect --format '{{.Image}}' alpine-check
    docker image inspect --format '{{.Id}}' alpine:3.20
    docker rm alpine-check

So sánh hai image ID. Trong trường hợp tag chưa bị cập nhật giữa hai thao tác, chúng cần chỉ đến cùng image local. Nếu tag đã được cập nhật, container đã tạo vẫn giữ image ID tại thời điểm create.

### Bước 7: Dọn dẹp tùy chọn

Nếu không cần giữ image trong lab:

    docker image rm alpine:3.20

Chỉ xóa image khi không còn container hoặc workflow nào cần dùng. Không cần xóa image chỉ để hoàn tất bài học.

## Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Pull bị denied hoặc unauthorized | Chưa đăng nhập, token hết hạn hoặc thiếu quyền repository | Kiểm tra registry host, login và quyền pull |
| Pull tag thành công nhưng image không như mong đợi | Tag đã được publisher di chuyển | Kiểm tra digest với release metadata |
| Tag không hiển thị trong RepoTags | Image được pull theo digest hoặc metadata local khác | Kiểm tra RepoDigests và inspect theo image ID |
| RepoDigests rỗng | Image local build/load hoặc không có repository digest được ghi nhận | Xác minh nguồn qua registry manifest và pipeline phát hành |
| Image chạy báo exec format error | Chọn sai architecture hoặc binary không tương thích | Kiểm tra Os/Architecture và manifest platform |
| Hai máy pull cùng tag nhưng nhận image khác | Tag thay đổi theo thời gian hoặc máy chọn platform khác | Pin digest và ghi nhận platform |
| Digest không khớp giá trị mong đợi | So nhầm index digest với platform manifest digest, sai repository hoặc tag đã đổi | Xác định loại digest và đối chiếu cùng cấp |
| Image ID khác manifest digest | Hai giá trị định danh object khác nhau | So RepoDigests với manifest digest; dùng Id cho config object |
| Pull xong nhưng container cũ vẫn chạy image cũ | Container đã được tạo từ image ID cũ | Recreate container từ image mới đã xác minh |
| Kubernetes không pull image mới | imagePullPolicy hoặc local cache khiến runtime không kiểm tra theo mong đợi | Kiểm tra policy, image reference và imageID trong Pod status |

## Ghi nhớ

Tag là nhãn dễ đọc do registry quản lý và có thể được cập nhật để trỏ đến nội dung khác. Pull theo tag giúp lấy image được tag tham chiếu tại thời điểm truy cập registry, nhưng chỉ nhìn tag không đủ xác minh nội dung. Digest định danh manifest cụ thể; với multi-platform image cần phân biệt digest của index với digest manifest cho từng platform.

Sau khi pull, kiểm tra RepoTags, RepoDigests, image ID, OS và architecture bằng docker image inspect hoặc podman image inspect. Image ID là digest của config object, không phải manifest digest. Dùng Buildx imagetools inspect để xem manifest trên registry và đối chiếu digest cùng platform. Nếu cần xác minh publisher, bổ sung chữ ký/provenance theo trust policy; digest đơn lẻ chỉ xác nhận nội dung khớp giá trị được cung cấp.

Trong pipeline triển khai, chọn registry/repository/tag rõ ràng, xác định platform, lấy digest từ nguồn tin cậy, pull, inspect, xác minh rồi mới tạo container. Với môi trường cần cùng một artifact trên mọi node, pin digest và ghi lại image ID, platform cùng thông tin phát hành để có thể truy vết chính xác image đã triển khai.
