# Lab chạy registry cục bộ, push image và pull lại bằng digest

## 1. Mục tiêu và kết quả cần đạt

Trong quy trình container, build image mới chỉ tạo ra artifact trên máy hoặc builder. Để triển khai ở nhiều môi trường, image cần được đưa vào một registry mà các Docker Engine có thể truy cập. Registry lưu manifest và các layer của image; client có thể push image lên registry, sau đó pull image về máy khác hoặc vào một thời điểm khác.

Bài lab này dựng một registry cục bộ bằng image chính thức của Docker Distribution, lưu dữ liệu registry trong named volume, build một image thử nghiệm, gắn tag theo địa chỉ registry, push image và pull lại bằng digest. Digest cho phép tham chiếu chính xác nội dung đã phát hành, kể cả khi tag có thể được cập nhật sang image khác.

Bài học thuộc chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Registry là mắt xích phân phối image giữa môi trường build và môi trường chạy container.

Sau bài lab, người học có thể:

- Giải thích vai trò của registry, repository, tag, manifest, layer và digest.
- Chạy registry cục bộ và kiểm tra endpoint API V2.
- Dùng named volume để giữ dữ liệu registry khi container registry được tạo lại.
- Build image thử nghiệm và tag theo hostname/port của registry.
- Push image và đọc digest do registry xác nhận.
- Pull image bằng tham chiếu repository@sha256:digest.
- Xác minh digest và chạy image đã pull.
- Phân biệt tag có thể thay đổi với digest định danh nội dung.
- Chẩn đoán lỗi kết nối, port, TLS, xác thực và sai repository path.
- Dọn tài nguyên lab mà vẫn hiểu rõ thao tác nào xóa dữ liệu registry.

## 2. Mô hình hoạt động

### 2.1. Registry nằm giữa build và runtime

Registry là dịch vụ lưu trữ và phân phối image. Docker Engine hoặc BuildKit đóng vai trò client khi push và pull. Trong lab, registry chạy dưới dạng một container riêng trên cùng Docker host.

~~~mermaid
flowchart LR
    A["Dockerfile + build context"] --> B["docker build"]
    B --> C["Image local"]
    C --> D["docker tag"]
    D --> E["docker push"]
    E --> F["Local Registry"]
    F --> G["docker pull bằng digest"]
    G --> H["Image được xác minh"]
    H --> I["docker run"]
~~~

Registry không chạy ứng dụng thay cho container runtime. Nó lưu và trả về manifest cùng các layer; Docker Engine tải image về rồi mới tạo container.

### 2.2. Các thành phần cần phân biệt

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Registry | Dịch vụ lưu trữ image | localhost:5000 |
| Repository | Tên nhóm image trong registry | lab/registry-demo |
| Tag | Nhãn dễ đọc, có thể được cập nhật | 1.0, stable |
| Manifest | Mô tả config và các layer của image | Manifest OCI hoặc Docker schema 2 |
| Manifest index | Trỏ đến nhiều manifest theo platform | Image đa kiến trúc |
| Layer | Nội dung filesystem được chia sẻ và phân phối | Layer Alpine, layer ứng dụng |
| Digest | Mã định danh nội dung được tính bằng hash | sha256:... |

Một tham chiếu image theo tag có dạng:

~~~text
localhost:5000/lab/registry-demo:1.0
~~~

Một tham chiếu theo digest có dạng:

~~~text
localhost:5000/lab/registry-demo@sha256:<digest>
~~~

Tag thuận tiện cho con người và quy trình release. Digest phù hợp khi cần ghim chính xác artifact đã kiểm thử hoặc phê duyệt.

## 3. Chuẩn bị môi trường lab

Cần có:

- Docker Engine đang hoạt động.
- Docker CLI có quyền kết nối đến daemon.
- Kết nối mạng để tải image registry và base image lần đầu.
- Cổng TCP 5000 còn trống trên Docker host.
- Quyền tạo container, volume và image.
- Một terminal để chạy lệnh.

Kiểm tra Docker:

~~~bash
docker version
docker info
docker context show
~~~

Xác nhận lệnh client kết nối đúng Docker Engine. Nếu đang dùng remote context, mọi địa chỉ localhost trong lệnh push/pull được hiểu từ phía Docker daemon, không phải nhất thiết từ máy đang mở terminal. Bài lab dùng daemon trên cùng máy để địa chỉ 127.0.0.1:5000 dễ kiểm tra.

Kiểm tra cổng 5000 chưa được một dịch vụ khác sử dụng. Nếu cổng đã bận, chọn cổng khác, ví dụ 5001, rồi dùng nhất quán địa chỉ đó trong các lệnh sau.

## 4. Tạo vùng lưu trữ bền vững cho registry

Registry lưu manifest và layer trong filesystem của nó. Nếu chỉ chạy registry container mà không gắn vùng lưu trữ riêng, dữ liệu có thể nằm trong writable layer của container và mất khi container bị xóa.

Tạo named volume:

~~~bash
docker volume create registry-data
~~~

Kiểm tra volume:

~~~bash
docker volume inspect registry-data
~~~

Volume này có vòng đời độc lập với container registry. Khi container registry được thay thế, container mới có thể gắn lại cùng volume để tiếp tục phục vụ các image đã push.

## 5. Chạy registry cục bộ

### 5.1. Khởi động registry

Chạy image registry chính thức:

~~~bash
docker run -d \
  --name local-registry \
  --restart unless-stopped \
  -p 127.0.0.1:5000:5000 \
  --mount type=volume,source=registry-data,target=/var/lib/registry \
  registry:2
~~~

Giải thích:

- `--name local-registry`: đặt tên container registry.
- `--restart unless-stopped`: tự khởi động lại container sau khi daemon restart, trừ khi đã được dừng có chủ đích.
- `-p 127.0.0.1:5000:5000`: chỉ publish cổng registry trên loopback của host.
- `--mount ...`: gắn named volume vào thư mục dữ liệu registry.
- `registry:2`: image Docker Distribution Registry v2 dùng cho lab.

Nếu cổng host đã đổi, ví dụ 5001, thay phần publish thành 127.0.0.1:5001:5000 và sử dụng localhost:5001 ở các bước sau.

### 5.2. Xác nhận container đang chạy

~~~bash
docker ps --filter name=local-registry
docker logs --tail=50 local-registry
docker inspect local-registry --format '{{json .Mounts}}'
~~~

Kiểm tra container có trạng thái running, log không báo lỗi khởi tạo và mount registry-data có destination là /var/lib/registry.

### 5.3. Kiểm tra Registry HTTP API V2

Dùng curl:

~~~bash
curl -i http://127.0.0.1:5000/v2/
~~~

Registry hoạt động thường trả HTTP 200 với body rỗng hoặc JSON nhỏ. Nếu registry được cấu hình xác thực, endpoint có thể trả HTTP 401 cùng header challenge; điều đó vẫn cho thấy dịch vụ đã phản hồi và yêu cầu đăng nhập.

Nếu không có curl, có thể dùng PowerShell:

~~~powershell
Invoke-WebRequest -Uri http://127.0.0.1:5000/v2/ -UseBasicParsing
~~~

Không chỉ dựa vào trạng thái container running. Kiểm tra API giúp xác nhận dịch vụ thực sự nhận request tại cổng đã publish.

## 6. Hiểu địa chỉ registry và cách đặt tên repository

Docker nhận diện registry từ phần đầu của image reference khi thành phần đó có hostname hoặc port. Trong bài lab:

- Registry host: localhost
- Registry port: 5000
- Repository: lab/registry-demo
- Tag: 1.0

Image reference đầy đủ:

~~~text
localhost:5000/lab/registry-demo:1.0
~~~

Không đặt tên repository có dấu cách hoặc viết hoa. Dùng chữ thường và dấu gạch ngang khi cần. Repository path phải nhất quán giữa tag, push, pull và kiểm tra API.

Nếu registry nằm trên máy khác, thay localhost bằng hostname hoặc địa chỉ IP mà Docker daemon có thể truy cập, ví dụ:

~~~text
registry.lab.example:5000/lab/registry-demo:1.0
~~~

Khi dùng registry trên mạng, phải cấu hình DNS, firewall, TLS và xác thực theo chính sách môi trường. Không mở registry không xác thực ra mạng công cộng.

## 7. Tạo image thử nghiệm

### 7.1. Tạo Dockerfile

Trong một thư mục lab trống, tạo file Dockerfile:

~~~dockerfile
FROM alpine:3.21

LABEL org.opencontainers.image.title="registry-demo"
LABEL org.opencontainers.image.description="Image used for a local registry lab"

CMD ["sh", "-c", "echo image-from-local-registry && sleep 3600"]
~~~

Image dùng Alpine để nhỏ gọn. Lệnh CMD in một thông báo rồi giữ container chạy trong một khoảng thời gian đủ để quan sát.

### 7.2. Build image

Chạy trong thư mục có Dockerfile:

~~~bash
docker build -t registry-demo:1.0 .
~~~

Kiểm tra image local:

~~~bash
docker image ls registry-demo
docker image inspect registry-demo:1.0 --format '{{.Id}}'
~~~

Lệnh build tạo image trên Docker daemon hiện tại. Image chưa được đưa vào registry cho đến khi thực hiện tag và push.

## 8. Tag image theo địa chỉ registry

Tạo một tag mới trỏ đến cùng image local:

~~~bash
docker tag registry-demo:1.0 localhost:5000/lab/registry-demo:1.0
~~~

Kiểm tra hai tag:

~~~bash
docker image ls registry-demo
docker image ls localhost:5000/lab/registry-demo
~~~

Tag không tạo một bản sao layer độc lập trên máy. Nó tạo thêm một tham chiếu tên đến image. Phần hostname và port trong tag cho Docker biết image cần được push đến registry nào.

Nếu tag sai hostname, port hoặc repository path, lệnh push có thể gửi đến registry khác hoặc báo lỗi không tìm thấy endpoint.

## 9. Push image lên registry

Chạy:

~~~bash
docker push localhost:5000/lab/registry-demo:1.0
~~~

Docker thực hiện các bước chính:

1. Kết nối registry tại localhost:5000.
2. Kiểm tra các layer đã có trên registry.
3. Upload những layer registry còn thiếu.
4. Gửi manifest của image và tag.
5. Nhận phản hồi xác nhận manifest đã được lưu.

Kết quả thường có dạng:

~~~text
The push refers to repository [localhost:5000/lab/registry-demo]
...
1.0: digest: sha256:0123456789abcdef... size: 856
~~~

Digest trong ví dụ là chuỗi minh họa. Hãy dùng digest thực tế do lệnh push trả về trên máy lab của mình.

### 9.1. Layer đã tồn tại có thể không upload lại

Nếu registry đã có layer cùng nội dung, Docker có thể bỏ qua việc upload layer đó. Đây là lý do push lần thứ hai có thể nhanh hơn. Registry lưu dữ liệu theo nội dung và manifest tham chiếu đến các layer tương ứng.

### 9.2. Push thành công có ý nghĩa gì?

Push thành công cho biết registry đã chấp nhận nội dung được gửi và manifest được gắn với reference/tag. Nó chưa chứng minh image sẽ chạy đúng trên mọi kiến trúc hoặc mọi môi trường. Cần pull lại, xác minh digest và chạy smoke test.

## 10. Ghi nhận digest của image

### 10.1. Lấy digest từ kết quả push

Ở cuối output của docker push, Docker thường in:

~~~text
1.0: digest: sha256:<digest> size: <bytes>
~~~

Sao chép đầy đủ giá trị bắt đầu bằng sha256: và lưu cùng release note hoặc log của pipeline. Không tự tạo digest từ tag và không rút ngắn digest khi dùng trong lệnh pull.

Digest là hash của manifest được registry chấp nhận trong lần push. Với image đơn platform trong bài lab, đây thường là digest manifest của image đó.

### 10.2. Kiểm tra tag và digest bằng docker image ls

~~~bash
docker image ls --digests localhost:5000/lab/registry-demo
~~~

Cột DIGEST có thể hiển thị digest nếu Docker đã ghi nhận metadata tương ứng. Tùy phiên bản và trạng thái image local, cột này có thể hiện <none>; khi đó dùng digest trong output push hoặc đọc header Registry API.

### 10.3. Đọc digest từ Registry API

Registry Distribution API hỗ trợ lấy manifest theo tag và trả header Docker-Content-Digest. Ví dụ:

~~~bash
curl -sI \
  -H "Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json" \
  http://127.0.0.1:5000/v2/lab/registry-demo/manifests/1.0
~~~

Tìm header:

~~~text
Docker-Content-Digest: sha256:<digest>
~~~

Digest trong header phải được dùng nguyên vẹn. Nếu registry yêu cầu xác thực, cần gửi credential theo cách an toàn phù hợp với môi trường.

### 10.4. Phân biệt digest manifest và digest index

Bài lab build một image đơn platform. Trong quy trình multi-platform, tag có thể trỏ đến manifest index chứa nhiều manifest con. Digest của index khác digest của từng manifest con. Khi pull theo digest của index, runtime chọn manifest con phù hợp với platform host.

Khi phát hành image đa kiến trúc, ghi rõ digest đang lưu là digest index hay digest manifest đơn; đừng so sánh hai cấp digest như thể chúng phải giống nhau.

## 11. Pull lại image bằng digest

### 11.1. Tạo tham chiếu bất biến

Giả sử lệnh push trả về digest:

~~~text
sha256:0123456789abcdef...
~~~

Tham chiếu đầy đủ:

~~~text
localhost:5000/lab/registry-demo@sha256:0123456789abcdef...
~~~

Thay phần ví dụ bằng toàn bộ digest thực tế. Không đưa tag vào sau dấu @; cú pháp digest reference sử dụng repository@digest.

### 11.2. Pull bằng digest

~~~bash
docker pull localhost:5000/lab/registry-demo@sha256:<digest>
~~~

Docker yêu cầu registry trả manifest có digest khớp tham chiếu. Nếu nội dung manifest không khớp digest yêu cầu, thao tác pull sẽ thất bại.

Pull bằng digest giúp tái lập chính xác nội dung đã kiểm tra, kể cả khi tag 1.0 sau này được cập nhật để trỏ đến image khác.

### 11.3. Xác minh image sau pull

~~~bash
docker image inspect localhost:5000/lab/registry-demo@sha256:<digest> \
  --format '{{.Id}} {{json .RepoDigests}}'
~~~

Có thể xem thêm:

~~~bash
docker image ls --digests localhost:5000/lab/registry-demo
~~~

Kiểm tra repository digest xuất hiện đúng reference. Image ID là định danh config image ở phía Docker; RepoDigest là digest của manifest/index ở registry. Hai giá trị này có thể khác nhau vì chúng định danh những đối tượng khác nhau.

## 12. Chạy image đã pull và xác minh hoạt động

Chạy container từ digest reference:

~~~bash
docker run --rm \
  localhost:5000/lab/registry-demo@sha256:<digest>
~~~

Kết quả mong đợi:

~~~text
image-from-local-registry
~~~

Lệnh run xác nhận Docker có thể sử dụng image đã pull và process trong image khởi chạy. Vì CMD có sleep 3600, container sẽ tiếp tục chạy đến khi hết thời gian; tùy chọn --rm tự xóa container khi process kết thúc.

Có thể dùng terminal khác để kiểm tra:

~~~bash
docker ps --filter ancestor=localhost:5000/lab/registry-demo:1.0
~~~

Nếu container kết thúc ngay sau khi in thông báo do đã chỉnh CMD khác, đó có thể là hành vi bình thường. Kiểm tra exit code và log trước khi kết luận image lỗi.

## 13. Kiểm tra registry đã lưu repository

### 13.1. Liệt kê repository

Với registry lab không bật xác thực:

~~~bash
curl http://127.0.0.1:5000/v2/_catalog
~~~

Kết quả có thể dạng:

~~~json
{
  "repositories": [
    "lab/registry-demo"
  ]
}
~~~

Endpoint catalog liệt kê repository mà registry công bố. Với registry lớn, kết quả có thể phân trang và không nhất thiết trả toàn bộ repository trong một response.

### 13.2. Liệt kê tag của repository

~~~bash
curl http://127.0.0.1:5000/v2/lab/registry-demo/tags/list
~~~

Kết quả ví dụ:

~~~json
{
  "name": "lab/registry-demo",
  "tags": [
    "1.0"
  ]
}
~~~

Catalog và tags/list xác nhận tên repository và tag. Để xác định chính xác artifact, vẫn dùng digest reference.

### 13.3. Kiểm tra dữ liệu registry còn sau khi recreate container

Có thể dừng và xóa container registry, rồi tạo lại container mới với cùng volume:

~~~bash
docker rm -f local-registry

docker run -d \
  --name local-registry \
  --restart unless-stopped \
  -p 127.0.0.1:5000:5000 \
  --mount type=volume,source=registry-data,target=/var/lib/registry \
  registry:2
~~~

Sau khi registry khởi động, kiểm tra lại:

~~~bash
curl http://127.0.0.1:5000/v2/lab/registry-demo/tags/list
~~~

Repository vẫn còn vì dữ liệu được lưu trong named volume registry-data, không phụ thuộc writable layer của container registry.

## 14. Tag có thể thay đổi, digest giữ nguyên nội dung

### 14.1. Tag là tên tham chiếu có thể cập nhật

Một tag như 1.0 hoặc stable có thể được push lại để trỏ đến manifest khác, tùy chính sách registry. Vì vậy, cùng một lệnh pull theo tag ở hai thời điểm có thể nhận nội dung khác nhau.

### 14.2. Digest định danh nội dung

Digest được tính từ nội dung manifest. Khi nội dung manifest thay đổi, digest tương ứng cũng thay đổi. Pull theo digest giúp client yêu cầu đúng nội dung đã được định danh.

Digest không thay thế chữ ký hoặc xác minh nguồn gốc. Nó xác nhận tính toàn vẹn theo hash của nội dung được tham chiếu, nhưng không tự chứng minh ai đã build image hoặc image có an toàn hay không. Với quy trình phát hành thực tế, kết hợp digest với chữ ký, provenance, SBOM và chính sách registry.

### 14.3. Thử cập nhật tag để thấy khác biệt

Trong lab, có thể sửa Dockerfile để output thay đổi, build lại cùng tag local, tag và push lại:

~~~bash
docker build -t registry-demo:1.0 .
docker tag registry-demo:1.0 localhost:5000/lab/registry-demo:1.0
docker push localhost:5000/lab/registry-demo:1.0
~~~

Lệnh push lần thứ hai có thể trả digest mới. So sánh digest cũ và mới. Digest cũ vẫn định danh manifest cũ nếu registry còn giữ nội dung đó; việc tag 1.0 chuyển sang manifest mới không làm digest cũ tự biến đổi.

Registry có thể có chính sách garbage collection và retention riêng. Nếu nội dung cũ đã bị thu gom hoặc xóa, pull digest cũ sẽ thất bại dù digest vẫn được ghi trong tài liệu release.

## 15. Bảo mật và cấu hình registry

### 15.1. Registry HTTP chỉ dùng cho lab cô lập

Bài lab publish registry trên loopback 127.0.0.1 để giới hạn phạm vi truy cập ở máy host. Không mở registry HTTP không xác thực ra mạng công cộng.

Docker daemon thường yêu cầu HTTPS với registry không thuộc nhóm loopback được xem là an toàn. Nếu dùng registry HTTP trên hostname/IP khác, có thể cần cấu hình insecure registry trong Docker daemon. Chỉ áp dụng trong môi trường thử nghiệm có kiểm soát, ghi rõ host:port và khởi động lại daemon theo quy trình của hệ điều hành.

Trong môi trường dùng chung, cấu hình TLS với certificate được tin cậy và xác thực người dùng. Không truyền credential trong URL hoặc ghi password vào shell history.

### 15.2. Khi cần dùng registry từ máy khác

Để client khác truy cập, cần:

- Publish port trên interface phù hợp, không chỉ loopback.
- Mở firewall cho nguồn được phép.
- Cấu hình DNS hoặc hostname ổn định.
- Bật TLS và xác thực.
- Cấu hình CA/certificate trên Docker daemon client.
- Giới hạn quyền push và pull theo repository.
- Có backup, retention và garbage collection có kế hoạch.

Thay đổi publish address thành 0.0.0.0:5000:5000 chỉ làm dịch vụ lắng nghe trên mọi interface; nó không tự cung cấp TLS, xác thực hoặc kiểm soát truy cập.

### 15.3. Không xóa volume để xử lý lỗi registry thông thường

Khi registry container lỗi, hãy đọc log, inspect mount và kiểm tra filesystem trước. Xóa registry-data sẽ xóa kho image của lab. Nếu cần tạo lại container, gắn lại volume hiện có.

## 16. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Connection refused | Registry chưa chạy hoặc port mapping sai | docker ps, docker logs, kiểm tra cổng host |
| Port is already allocated | Cổng 5000 đã được dịch vụ khác sử dụng | Chọn cổng host khác và sửa mọi reference |
| HTTP response to HTTPS client | Docker daemon đang yêu cầu TLS cho registry HTTP | Dùng loopback cho lab hoặc cấu hình TLS; chỉ cấu hình insecure registry trong lab cô lập |
| unauthorized: authentication required | Registry bật auth hoặc credential không hợp lệ | Đăng nhập bằng docker login và kiểm tra quyền repository |
| denied: requested access | Repository path hoặc quyền push không đúng | Kiểm tra namespace/repository và ACL |
| no basic auth credentials | Client chưa gửi credential cần thiết | docker login vào đúng registry hostname:port |
| manifest unknown | Tag hoặc digest chưa tồn tại trong repository | Kiểm tra output push, tags/list và reference |
| name unknown | Repository path sai hoặc chưa được push | Đối chiếu đường dẫn trong tag/push/pull |
| digest mismatch hoặc pull không tìm thấy | Digest sai, bị cắt hoặc nội dung không còn trong registry | Sao chép toàn bộ digest từ push/API và kiểm tra retention |
| Registry mất image sau recreate | Dữ liệu chỉ nằm trong writable layer hoặc volume không được gắn lại | Kiểm tra Mounts và gắn lại registry-data |
| Registry container thoát liên tục | Cấu hình, quyền filesystem hoặc storage lỗi | docker logs, inspect volume, kiểm tra quyền và dung lượng |

### 16.1. Thu thập thông tin khi push thất bại

~~~bash
docker ps -a --filter name=local-registry
docker logs --tail=100 local-registry
docker inspect local-registry --format '{{json .Mounts}}'
curl -i http://127.0.0.1:5000/v2/
docker context show
~~~

Đọc lỗi từ Docker CLI và log registry cùng thời điểm. Lỗi phía client có thể do TLS, DNS hoặc credential; log registry giúp xác định request có đến dịch vụ hay không.

### 16.2. Kiểm tra dung lượng volume

~~~bash
docker volume inspect registry-data
docker system df -v
~~~

Nếu filesystem đầy, registry có thể không ghi được layer hoặc manifest. Kiểm tra host filesystem và storage backend; không xóa file nội bộ trong volume bằng thao tác thủ công khi registry đang chạy.

## 17. Dọn dẹp tài nguyên lab

### 17.1. Xóa container registry nhưng giữ dữ liệu

Nếu muốn dừng registry và giữ repository cho lần thực hành sau:

~~~bash
docker rm -f local-registry
~~~

Named volume registry-data vẫn tồn tại. Khi cần sử dụng lại, chạy container registry mới và gắn cùng volume.

### 17.2. Xóa image thử nghiệm local

Sau khi không cần image local:

~~~bash
docker image rm registry-demo:1.0
docker image rm localhost:5000/lab/registry-demo:1.0
~~~

Việc xóa tag local không tự xóa repository trên registry. Registry giữ dữ liệu riêng trong registry-data.

### 17.3. Xóa toàn bộ dữ liệu registry

Chỉ khi chắc chắn không cần các image đã push, có thể xóa volume:

~~~bash
docker rm -f local-registry
docker volume rm registry-data
~~~

Lệnh xóa volume sẽ xóa dữ liệu registry local. Không chạy lệnh này nếu volume chứa image cần giữ. Trong môi trường dùng chung, chỉ người quản lý registry mới thực hiện cleanup theo retention và garbage collection policy.

## 18. Bài tập củng cố và tiêu chí hoàn thành

Tự thực hiện lại quy trình mà không sao chép digest từ ví dụ:

1. Tạo named volume cho registry.
2. Chạy registry trên loopback port 5000.
3. Xác nhận endpoint /v2/ phản hồi.
4. Build image có nội dung nhận diện riêng.
5. Tag image theo localhost:5000/<repository>:<tag>.
6. Push image và ghi lại digest thực tế.
7. Pull bằng repository@sha256:<digest>.
8. Xác minh RepoDigests bằng docker image inspect.
9. Chạy image đã pull và xác nhận output.
10. Xóa container registry, tạo lại với cùng volume và kiểm tra tag vẫn tồn tại.
11. Giải thích vì sao tag và digest có hành vi khác nhau.
12. Dọn tài nguyên lab theo lựa chọn giữ hoặc xóa registry data.

Tiêu chí hoàn thành:

- Registry API V2 phản hồi.
- Container registry gắn đúng named volume.
- Image được push thành công.
- Digest được ghi nhận đầy đủ từ registry.
- Pull bằng digest thành công.
- Image sau pull chạy được.
- Dữ liệu registry vẫn còn sau khi recreate container registry.
- Người học phân biệt được xóa container registry với xóa volume registry-data.

## 19. Kết luận

Registry cục bộ cung cấp một môi trường thực hành hoàn chỉnh cho luồng phân phối image: build, tag, push, lấy digest, pull lại và chạy image. Named volume gắn tại /var/lib/registry giúp dữ liệu repository tồn tại qua việc thay container registry. Kiểm tra endpoint API V2, log và mount xác nhận dịch vụ hoạt động đúng.

Tag là tên tham chiếu có thể được cập nhật, trong khi digest định danh nội dung manifest cụ thể. Dùng repository@sha256:digest giúp pull đúng artifact đã được kiểm tra và ghi nhận. Với image đa kiến trúc, cần phân biệt digest của manifest index với digest của manifest con theo platform.

Bài lab sử dụng HTTP trên loopback và không bật xác thực để đơn giản hóa môi trường cô lập. Registry dùng chung cần TLS, xác thực, phân quyền, backup và retention. Khi hoàn tất, hãy phân biệt thao tác xóa container registry với thao tác xóa volume registry-data để tránh mất toàn bộ image đã push.
