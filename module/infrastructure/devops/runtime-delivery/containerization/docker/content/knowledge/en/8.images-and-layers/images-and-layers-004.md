# Tải, liệt kê và kiểm tra image bằng pull, image ls, image inspect

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **image**, **container**, **repository**, **tag**, **digest**, **image ID** và các lớp hệ thống tệp (*layers*).
- Sử dụng `docker pull` để lấy image từ registry, chọn phiên bản bằng tag hoặc digest và chọn nền tảng CPU/hệ điều hành khi cần.
- Sử dụng `docker image ls` để liệt kê, lọc, định dạng và đọc thông tin image hiện có trên Docker Engine.
- Sử dụng `docker image inspect` và Go template để kiểm tra cấu hình image, kiến trúc, digest, lớp hệ thống tệp và các giá trị mặc định khi khởi chạy container.
- Phân biệt dữ liệu mà các lệnh trên **chứng minh được** với những điều cần kiểm tra thêm, nhất là khi tối ưu bản dựng hoặc đánh giá bảo mật chuỗi cung ứng.
- Chẩn đoán các lỗi thường gặp khi tải image, sai platform, thiếu quyền registry hoặc nhầm Docker context.

## 1. Image nằm ở đâu trong kiến trúc Docker?

**Docker image** là gói nội dung dùng làm cơ sở tạo container: có các lớp hệ thống tệp chỉ đọc và metadata cấu hình như command, environment, working directory, user, entrypoint. Image không tự là một tiến trình đang chạy.

**Container** là một thực thể runtime được tạo từ image, bổ sung trạng thái tiến trình, cấu hình tài nguyên, network, mount và một lớp filesystem có thể ghi tùy cơ chế lưu trữ. Một image có thể được dùng để tạo nhiều container.

~~~mermaid
flowchart LR
    A["Registry<br/>Chứa repository và image metadata/layers"] -->|"docker pull"| B["Image store của Docker Engine"]
    C["Docker CLI<br/>image ls / image inspect"] -->|"Docker API"| B
    B -->|"docker run / create"| D["Container A<br/>Image layers + writable layer"]
    B -->|"docker run / create"| E["Container B<br/>Image layers + writable layer"]
~~~

Một lệnh `docker pull alpine:3.21` yêu cầu Docker Engine tải một image từ registry (hoặc sử dụng phần dữ liệu đã có). **Lệnh này không tạo hay khởi chạy container**. Một lệnh `docker image ls` chỉ xem image trong **image store của Docker Engine được chọn**, chứ không tìm mọi image trên Internet.

Khi Docker CLI dùng context từ xa, image được tải và lưu ở **Docker Engine từ xa**. Ví dụ, sau `docker --context staging pull alpine:3.21`, image thuộc image store ở staging; máy cá nhân không tự nhận một bản sao chỉ vì đã chạy lệnh.

## 2. Hiểu cú pháp định danh image: registry, repository, tag, digest

Một image có thể được tham chiếu theo dạng:

~~~text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG]
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY@sha256:DIGEST_HEX
~~~

Trong đó phần trong dấu ngoặc vuông là thành phần có thể có hoặc không có. `DIGEST_HEX` tượng trưng cho chuỗi SHA-256 thực tế do registry cung cấp; đây chưa phải lệnh chạy được.

| Ví dụ | Ý nghĩa |
| --- | --- |
| `alpine:3.21` | Repository `alpine` trên Docker Hub, tag `3.21`. |
| `nginx:stable-alpine` | Repository `nginx` trên Docker Hub, tag mang tên `stable-alpine`. |
| `myteam/api:1.4.2` | Repository `myteam/api` trên Docker Hub, tag `1.4.2`. |
| `registry.example.internal:5000/team/api:1.4.2` | Registry riêng, có namespace và tag rõ ràng. |
| `alpine@sha256:<digest-thực-tế>` | Cố định nội dung được tham chiếu bằng digest lấy từ registry. |

Nếu bỏ registry host, Docker mặc định tìm trên Docker Hub (`docker.io`). Với image chính thức như `alpine`, namespace mặc định thường là `library`. Nếu bỏ tag, Docker dùng `:latest`: **“latest” chỉ là tên một tag, không phải cam kết đó là phiên bản mới nhất, an toàn nhất hoặc có số phiên bản lớn nhất**.

### Tag có thể thay đổi, digest đại diện cho nội dung

Một repository có thể gắn nhiều tag tới cùng một image, chẳng hạn `1.4` và `stable`. Chủ sở hữu repository có thể cập nhật tag để trỏ tới nội dung khác; việc cùng dùng một tag trên hai lần pull vào hai thời điểm không đảm bảo cùng byte.

Digest `sha256:...` là định danh theo nội dung của một đối tượng registry như manifest hoặc image index. Việc pull bằng digest giúp **cố định đối tượng được tham chiếu** thay vì để tag tự thay đổi. Tuy nhiên:

- Digest không chứng minh image được tạo bởi người đáng tin cậy, không chứa lỗ hổng hay đã được ký.
- Registry phải còn cung cấp đối tượng đó; nội dung theo digest không tự bảo đảm còn tồn tại mãi.
- Nếu đã pin một digest, bạn phải chủ động cập nhật digest để nhận bản vá mới.
- Với image đa nền tảng, digest có thể chỉ đến **image index** chứa nhiều manifest theo platform hoặc đến một manifest của platform cụ thể.

Vì vậy, có thể dùng tag trong môi trường học tập, nhưng triển khai cần tái lập chính xác thường dùng digest và kết hợp quy trình kiểm tra nguồn, lỗ hổng, chữ ký và chính sách phát hành.

## 3. Image nhiều layer hoạt động như thế nào?

Một image không nhất thiết là một file tar duy nhất. Theo mô hình OCI/Docker, registry lưu **manifest**, **image configuration** và những **layer blobs**. Khi pull, engine tải những thành phần cần thiết cho image/platform đã chọn; các lớp theo địa chỉ nội dung có thể được tái sử dụng giữa nhiều image.

~~~mermaid
flowchart TD
    T["Tên image:tag"] --> I{"Image index<br/>nếu là multi-platform"}
    I -->|"linux/amd64"| M1["Platform manifest amd64"]
    I -->|"linux/arm64"| M2["Platform manifest arm64"]
    M1 --> C["Image config<br/>Env, Cmd, Entrypoint, OS/Arch"]
    M1 --> L["Filesystem layers<br/>nội dung và checksum"]
    M2 --> C2["Image config khác"]
    M2 --> L2["Layers cho arm64"]
~~~

Image một nền tảng có thể được tham chiếu trực tiếp bởi manifest, không cần image index. Mỗi platform thường có image config và tập layer riêng, nhưng một số layer dữ liệu có thể được dùng chung khi nội dung trùng nhau.

Ví dụ hai image ứng dụng cùng dựa trên một base image Linux có thể dùng lại nhiều lớp base. Khi layer đã có trong image store, Docker có thể bỏ qua việc tải lại nội dung đó.

**Cần phân biệt ba loại digest/ID:**

| Giá trị | Thường nhìn thấy tại đâu? | Nó định danh cái gì? |
| --- | --- | --- |
| **Image ID** | `docker image ls`, `.Id` trong inspect | Theo mô hình image hiện hành, là digest SHA-256 của **image config JSON**. |
| **Repository digest** | `docker image ls --digests`, `.RepoDigests` | Tham chiếu dạng repository@digest của đối tượng manifest/index trên registry; có thể không có với image chỉ được build local. |
| **Layer DiffID** | `.RootFS.Layers` trong inspect | Digest của nội dung lớp filesystem **chưa nén**. Không nhất thiết trùng digest layer blob **đã nén** trên registry. |

Khi so sánh hai trường, đừng chỉ thấy cùng tiền tố `sha256:` rồi kết luận chúng phải bằng nhau. **Image ID, manifest digest và layer DiffID định danh các đối tượng khác nhau**.

### Xóa file trong lớp sau không làm lớp trước nhỏ đi

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /data && echo secret-example > /data/temp.txt
RUN rm /data/temp.txt
CMD ["sh"]
~~~

File không còn hiện diện trong filesystem hợp nhất cuối cùng, nhưng nội dung của lớp trước vẫn có thể tồn tại trong lịch sử/layer image. Xóa ở một lớp sau thường tạo chỉ dẫn che hoặc xóa file (whiteout) mà không lấy lại toàn bộ dung lượng layer cũ.

Do đó không nên đặt token, mật khẩu hay tài liệu bí mật trong `RUN`, `COPY` rồi xóa ở lớp tiếp theo. Đây là lý do tối ưu Dockerfile và bảo mật chuỗi cung ứng phải xem xét lịch sử build, layer và quy trình đưa secret vào bản dựng.

## 4. Tải image bằng `docker pull`

Cú pháp:

~~~text
docker pull [OPTIONS] NAME[:TAG|@DIGEST]
docker image pull [OPTIONS] NAME[:TAG|@DIGEST]
~~~

`docker pull` là dạng viết tắt của `docker image pull`. Ví dụ:

~~~bash
# Tải image có tag cụ thể từ Docker Hub
docker pull alpine:3.21

# Cú pháp đầy đủ tương đương
docker image pull alpine:3.21
~~~

Thông tin đầu ra thường mô tả repository/tag, các layer, digest và kết quả tải. Ví dụ minh họa đã rút gọn:

~~~text
3.21: Pulling from library/alpine
...: Pull complete
Digest: sha256:<digest-thuc-te-do-registry-tra-ve>
Status: Downloaded newer image for alpine:3.21
docker.io/library/alpine:3.21
~~~

Nếu image/layer cần thiết đã có trong store, Docker có thể thông báo `Already exists` hoặc `Image is up to date`. Thông báo thành công không có nghĩa mọi layer đều được tải lại. Digest trong ví dụ là **placeholder**: không được copy nguyên dòng để làm digest pin.

### Tham số quan trọng của pull

| Cú pháp | Tác dụng | Khi nào dùng |
| --- | --- | --- |
| `docker pull NAME:TAG` | Tải image được tag trỏ tới, theo platform phù hợp với engine nếu không chỉ định. | Workflow phổ biến. |
| `docker pull NAME@sha256:...` | Tải theo digest thực tế. | Muốn tái lập đúng nội dung. |
| `docker pull --platform linux/amd64 NAME:TAG` | Chọn platform cụ thể nếu registry/engine hỗ trợ. | Khi build/chạy khác kiến trúc máy host, cần kiểm tra tương thích. |
| `docker pull --quiet NAME:TAG` | Giảm độ chi tiết của output. | Script chỉ cần phản hồi ngắn. |
| `docker pull --all-tags NAME` | Yêu cầu tải tất cả tag trong repository. | Trường hợp kiểm tra đặc biệt; có thể tải rất nhiều dữ liệu. |

Trên host ARM64, lệnh `--platform linux/amd64` có thể tải image amd64, nhưng **không bảo đảm chạy được trên ARM64** nếu không có cơ chế giả lập/tương thích. Đồng thời, cách lưu nhiều platform trong local image store phụ thuộc phiên bản Docker Engine và backend image store. Không dùng `--all-tags` cho repository lớn chỉ để kiểm tra một phiên bản.

### Khi đổi registry

~~~bash
# Mẫu tham chiếu đến một registry nội bộ; chỉ chạy khi registry thực sự tồn tại
docker pull registry.example.internal:5000/team/api:1.4.2
~~~

Phần `registry.example.internal:5000` là hostname/cổng registry, **không phải URL có `https://` ở đầu**. Docker sẽ dùng cơ chế kết nối registry được engine cấu hình, thường qua HTTPS.

Với private registry, trước tiên có thể cần:

~~~bash
docker login registry.example.internal:5000
docker pull registry.example.internal:5000/team/api:1.4.2
~~~

Chỉ dùng tên registry và tài khoản bạn được cấp quyền; không đưa mật khẩu vào lịch sử shell bằng `docker login -p ...`. Ưu tiên đăng nhập tương tác, credential helper/credential store hoặc cơ chế secret của CI. `docker login` xác thực quyền truy cập, **không chứng minh nội dung image là đáng tin cậy**.

### Image được tải ở đâu khi đang dùng context từ xa?

~~~bash
# Những lệnh này chỉ mang tính minh họa nếu đã có context staging
docker --context staging pull alpine:3.21
docker --context staging image ls alpine
~~~

Image được lưu tại Docker Engine mà `staging` trỏ tới. Máy local có thể chưa thấy image đó:

~~~bash
docker --context default image ls alpine
~~~

Tên `default` không phải tên context local duy nhất trên mọi máy, đặc biệt với Docker Desktop. Dùng `docker context ls` để xác định tên chính xác. Việc kéo image vào Docker Engine từ xa cũng phụ thuộc **đường mạng, proxy và quyền registry của luồng kết nối liên quan**, không nhất thiết giống đường mạng tải file trên laptop.

## 5. Liệt kê image bằng `docker image ls`

Cú pháp:

~~~bash
docker image ls

# Các cách gọi tương đương
docker images
docker image list
~~~

Đầu ra thường có:

~~~text
REPOSITORY   TAG     IMAGE ID       CREATED        SIZE
alpine       3.21    <short-id>     <age>          <size>
~~~

Đây là **đầu ra minh họa**; giá trị ID, thời gian và dung lượng tùy image/platform mà bạn đã tải.

| Cột | Diễn giải đúng |
| --- | --- |
| **REPOSITORY** | Tên repository trong tham chiếu image, có thể gồm namespace/registry. |
| **TAG** | Tag của tham chiếu image hiện có trong store. |
| **IMAGE ID** | Dạng rút gọn của image ID; dùng `--no-trunc` để xem đầy đủ. |
| **CREATED** | Thời điểm tạo image được lưu trong metadata, **không phải thời điểm vừa pull**. |
| **SIZE** | Giá trị kích thước image Docker hiển thị; các layer có thể **được chia sẻ**, không nên cộng từng dòng để suy ra dung lượng đĩa thực tế. |

### Liệt kê, lọc và định dạng

~~~bash
# Tìm image liên quan đến repository alpine
docker image ls alpine

# Xem cột digest nếu có dữ liệu từ registry
docker image ls --digests

# Hiển thị image ID đầy đủ
docker image ls --no-trunc

# Chỉ xem image có tham chiếu phù hợp
docker image ls --filter "reference=alpine:3.21"

# Tìm image không có tag dạng dangling
docker image ls --filter "dangling=true"

# Chỉ trả về image ID
docker image ls --quiet

# Định dạng đầu ra bằng Go template
docker image ls --format 'table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.Size}}'
~~~

Tùy chọn `--filter` có thể được dùng nhiều lần để lọc theo các điều kiện hỗ trợ như `reference`, `dangling` và `label`. `docker image ls --all` mở rộng cách liệt kê để gồm cả image trung gian hoặc mục không hiện trong danh sách mặc định, tùy mô hình image store và build backend.

### Phân biệt untagged, dangling và unused

Khi thấy `<none>` ở cột repository hoặc tag, **đừng vội xóa**. Nó chỉ thể hiện một tham chiếu tên/tag đang thiếu; cần kiểm tra có container hoặc image khác đang phụ thuộc hay không.

- **Untagged:** image không còn một tag tương ứng tại một tham chiếu; có thể vẫn có digest hoặc liên hệ với đối tượng khác.
- **Dangling:** tiêu chí bộ lọc Docker áp dụng cho image không có tham chiếu hữu ích theo cách engine đánh giá; thường xuất hiện sau build/tag cập nhật.
- **Unused:** không được container nào tham chiếu. Không phải mọi image unused đều được liệt kê bởi `dangling=true`.

`docker image prune` và đặc biệt `docker image prune -a` có thể thu hồi dữ liệu vượt phạm vi bạn đang quan sát. Trên một host dùng chung, nên **xác minh container, build cache và nhu cầu rollback trước**. Trong bài thực hành, chỉ dùng các lệnh liệt kê, không cần prune.

### SIZE có phải dung lượng thật đang bị chiếm trên đĩa?

Không nên cộng cột SIZE của mọi dòng. Hai tag có thể cùng image ID; các image khác nhau có thể dùng chung layer. Để nhìn dung lượng storage có thể thu hồi, kết hợp:

~~~bash
docker system df
docker system df --verbose
~~~

`docker system df` thể hiện thống kê dung lượng liên quan image, container, local volume và build cache theo khả năng backend. Kết quả còn phụ thuộc cơ chế storage/daemon, nên vẫn cần đối chiếu dung lượng filesystem của host khi phân tích sự cố đầy đĩa.

## 6. Kiểm tra sâu metadata bằng `docker image inspect`

Cú pháp:

~~~text
docker image inspect [OPTIONS] IMAGE [IMAGE...]
~~~

Ví dụ:

~~~bash
docker image inspect alpine:3.21
~~~

Lệnh trả một **mảng JSON** chứa metadata của image, không khởi chạy tiến trình. Với image đã được pull, những trường thường hữu ích:

| Trường JSON | Ý nghĩa |
| --- | --- |
| `Id` | Image ID đầy đủ, thường dạng `sha256:...`. |
| `RepoTags` | Những tham chiếu repository:tag cục bộ tới image. |
| `RepoDigests` | Những tham chiếu repository@digest được engine ghi nhận; có thể rỗng hoặc khác nhau theo provenance/platform. |
| `Created` | Thời điểm tạo image trong metadata. |
| `Os` / `Architecture` / `Variant` | Hệ điều hành, kiến trúc CPU và variant nếu có. |
| `Config.Env` | Những biến môi trường mặc định được lưu trong image. |
| `Config.Entrypoint` / `Config.Cmd` | Cấu hình khởi chạy mặc định; có thể bị override khi tạo container. |
| `Config.WorkingDir` / `Config.User` | Thư mục làm việc và user mặc định; giá trị rỗng không nên tự suy diễn là không có đặc quyền. |
| `Config.ExposedPorts` / `Config.Volumes` | Khai báo port và đường dẫn volume trong metadata image; **không phải port đã publish hoặc volume đã được tạo**. |
| `RootFS.Layers` | Danh sách DiffID của các lớp filesystem ở dạng không nén. |
| `Size` | Giá trị kích thước image theo Docker Engine; cách hiển thị có thể thay đổi theo backend. |

Các trường có thể thiếu hoặc có giá trị khác nhau theo image, backend, image store và phiên bản Docker. Đừng viết script giả định mọi image đều có `RepoDigests[0]` hoặc `Config.Cmd` không rỗng.

### Dùng Go template thay vì đọc JSON dài

~~~bash
# Danh tính và platform
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' alpine:3.21

# Các tham chiếu hiện có
docker image inspect --format 'TAGS={{json .RepoTags}}' alpine:3.21
docker image inspect --format 'DIGESTS={{json .RepoDigests}}' alpine:3.21

# Cấu hình mặc định khi chạy
docker image inspect --format 'USER={{.Config.User}} DIR={{.Config.WorkingDir}}' alpine:3.21
docker image inspect --format 'ENTRYPOINT={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' alpine:3.21
docker image inspect --format 'ENV={{json .Config.Env}}' alpine:3.21

# Danh sách lớp filesystem
docker image inspect --format 'LAYERS={{json .RootFS.Layers}}' alpine:3.21
~~~

`--format` sử dụng Go template. Hàm `json` giúp xuất mảng/object theo cú pháp JSON thay vì biểu diễn mặc định khó parse. Trên Bash và PowerShell, nhiều ví dụ dùng dấu nháy đơn để giữ nguyên phần `{{...}}`; nếu chạy trên Windows cmd.exe, quy tắc quote khác, nên dùng dấu nháy kép hoặc kiểm tra cách shell chuyển chuỗi.

Nếu cần một trường đơn để dùng trong script:

~~~bash
docker image inspect --format '{{.Id}}' alpine:3.21
docker image inspect --format '{{.Architecture}}' alpine:3.21
~~~

### Tại sao không dùng `docker inspect` chung cho mọi đối tượng?

`docker inspect` có thể truy vấn container, image, network, volume và nhiều loại đối tượng khác. Nếu tên trùng nhau, việc dựa vào loại mặc định có thể gây hiểu nhầm. Muốn kiểm tra image, ưu tiên **`docker image inspect IMAGE`** hoặc **`docker inspect --type=image IMAGE`**.

Ví dụ phân biệt:

~~~bash
# Xem metadata của image
docker image inspect alpine:3.21

# Chỉ inspect đối tượng loại image
docker inspect --type=image alpine:3.21
~~~

Đối tượng **container** có những trường runtime như `HostConfig`, `State`, `NetworkSettings`, mount và giới hạn tài nguyên. Metadata image **không chứng minh** một container cụ thể có đang chạy, đang publish cổng hay đã bật `--privileged`.

## 7. Image inspect cho biết gì về khả năng chạy ứng dụng?

### 7.1. Cấu hình mặc định không đồng nghĩa cấu hình runtime

Ví dụ image có:

~~~json
{
  "Config": {
    "User": "10001:10001",
    "WorkingDir": "/app",
    "Entrypoint": ["/app/server"],
    "Cmd": ["--port", "8080"],
    "ExposedPorts": {"8080/tcp": {}}
  }
}
~~~

Đây chỉ là **đoạn JSON minh họa**. Khi tạo container:

- `docker run --user 20000:20000` có thể override user mặc định.
- `docker run -p 18080:8080` tạo port binding ở host; `ExposedPorts` trong image tự nó không publish cổng.
- `docker run -e MODE=production` có thể bổ sung/ghi đè biến môi trường.
- `docker run --entrypoint ...` có thể thay entrypoint.
- Compose có thể cung cấp command, user, volume và các lựa chọn runtime khác.

Vì vậy, `docker image inspect` phù hợp để đọc **hợp đồng khởi chạy mặc định**, còn `docker container inspect` dùng để xem **thực tế đã cấu hình cho container**.

### 7.2. Điều tra lỗi sai kiến trúc

Giả sử một image được build cho ARM64 nhưng được triển khai trên host AMD64 không có giả lập thích hợp. Lệnh inspect có thể giúp so sánh:

~~~bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' ten-image:tag
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Thay `ten-image:tag` bằng tên thật. Nếu kết quả khác nhau, cần kiểm tra image có manifest đúng platform và runtime/host có hỗ trợ hay không. `docker pull --platform linux/amd64 ten-image:tag` chỉ thành công nếu registry có biến thể đó và backend hỗ trợ; nó **không tự biên dịch lại binary**.

Trên Docker Engine mới hỗ trợ multi-platform local image store và API phù hợp, `docker image inspect --platform linux/amd64 IMAGE` có thể xem biến thể cụ thể (API 1.49+); ở backend cũ hoặc image không có biến thể đó, lệnh có thể báo lỗi. Với trường hợp phức tạp, cần phân biệt **image index trên registry** và **những platform đang được lưu cục bộ**.

## 8. Quan hệ giữa `image inspect`, `history` và layer

Muốn hiểu vì sao image lớn hoặc chứa một file, `docker image inspect` cho thông tin layer DiffID, nhưng chưa nói mỗi lệnh build thêm bao nhiêu dữ liệu. Kết hợp với:

~~~bash
docker image history alpine:3.21
docker image history --no-trunc alpine:3.21
~~~

`docker image history` hiển thị các mục lịch sử build và kích thước liên quan. **Không phải mọi mục lịch sử tương ứng một layer filesystem khác nhau**: một số chỉ thay đổi metadata như `ENV`, `CMD`, `LABEL`. Ngược lại, kích thước layer hiển thị và mức chiếm đĩa thực tế còn phụ thuộc nén, chia sẻ lớp và cách lưu image.

| Câu hỏi | Công cụ bắt đầu | Giới hạn của kết quả |
| --- | --- | --- |
| Image có bao nhiêu lớp filesystem? | `docker image inspect --format '{{json .RootFS.Layers}}' IMAGE` | Danh sách DiffID không tự cho biết lệnh Dockerfile nào đã tạo mỗi lớp. |
| Layer nào thường làm image tăng kích thước? | `docker image history IMAGE` | History có thể được tạo bởi builder hoặc metadata, không luôn ánh xạ 1-1 với layer. |
| Nhiều image chia sẻ bao nhiêu dung lượng? | `docker system df --verbose` | Cách tính phụ thuộc image store và build cache. |
| Image có thuộc platform cần chạy? | `docker image inspect` và metadata registry | Chỉ đúng khi image/platform được kiểm tra; không chứng minh app hoạt động. |
| Trong image có secret hoặc lỗ hổng không? | Quét image/SBOM/chính sách bảo mật riêng | `inspect` chỉ hiển thị metadata, không phải phép quét đầy đủ. |

Trong tối ưu Dockerfile/BuildKit, tránh dựa vào số lượng layer như thước đo duy nhất. Cần đánh giá **nội dung layer, cache reuse, size thực tế, tốc độ build và thông tin nhạy cảm**.

## 9. Thực hành hoàn chỉnh: pull → ls → inspect

Bài thực hành sau không cần tạo container, chỉ tải và quan sát image. Điều kiện: có Docker CLI kết nối tới Linux Docker Engine, quyền truy cập registry và dung lượng ổ đĩa phù hợp. Dùng image `alpine:3.21` để ví dụ nhất quán.

### Bước 1 — Xác nhận Docker Engine đích

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
~~~

Đây là bước quan trọng nếu trước đó bạn đã chuyển context sang môi trường khác: pull sẽ lưu image trên engine được chọn. Với môi trường production, chỉ tải image theo quy trình được phép.

### Bước 2 — Tải và xác nhận image

~~~bash
docker pull alpine:3.21
docker image ls --filter "reference=alpine:3.21"
docker image ls --digests alpine
~~~

Quan sát:

- Sau pull, một hàng `alpine 3.21` thường xuất hiện trong danh sách local.
- Trường `CREATED` có thể cũ hơn thời điểm hiện tại vì phản ánh thời điểm image được tạo.
- Nếu có nhiều tag cùng image ID, chúng có thể tham chiếu cùng nội dung và không cần tải layer trùng.
- Cột `DIGEST` có thể hiển thị `<none>` trong một số tình huống; khi cần đối chiếu, xem cả `RepoDigests` bằng inspect và thông tin từ registry.

### Bước 3 — Kiểm tra danh tính, platform, cấu hình

~~~bash
docker image inspect --format 'ID={{.Id}}' alpine:3.21
docker image inspect --format 'OS={{.Os}} Arch={{.Architecture}}' alpine:3.21
docker image inspect --format 'RepoTags={{json .RepoTags}}' alpine:3.21
docker image inspect --format 'RepoDigests={{json .RepoDigests}}' alpine:3.21
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' alpine:3.21
docker image inspect --format 'Layers={{json .RootFS.Layers}}' alpine:3.21
~~~

Từ kết quả thực tế, hãy trả lời: image đang dùng OS/architecture nào; có bao nhiêu DiffID trong `RootFS.Layers`; những tag nào trỏ đến nó; có repository digest nào được ghi lại không; CMD mặc định là gì?

### Bước 4 — Đối chiếu dung lượng và lịch sử

~~~bash
docker image ls alpine
docker image history alpine:3.21
docker system df
~~~

Không cần kết luận “số byte image lưu trên đĩa” chỉ bằng một phép cộng. Có thể nhiều image cùng dùng chung layer và nhiều đối tượng của Docker Engine dùng chung không gian lưu trữ.

### Bước 5 — Quan sát sự khác biệt giữa tag và ID

Để hiểu rằng tag là tham chiếu, có thể gắn thêm **một tag cục bộ riêng**:

~~~bash
docker image tag alpine:3.21 alpine:lab-image-inspect
docker image ls alpine
docker image inspect --format 'ID={{.Id}} Tags={{json .RepoTags}}' alpine:lab-image-inspect
~~~

Bạn sẽ thường thấy `alpine:3.21` và `alpine:lab-image-inspect` có **cùng image ID**. Tạo một tag mới không tạo bản sao của toàn bộ filesystem layer.

Xóa **chỉ tag thực hành** khi hoàn thành:

~~~bash
docker image rm alpine:lab-image-inspect
docker image ls alpine
~~~

Lệnh `docker image rm` có thể gỡ tham chiếu thay vì xóa ngay layer đang được tham chiếu ở nơi khác. Bài thực hành **không yêu cầu xóa `alpine:3.21`**, không dùng prune và không đụng các image phục vụ workload khác.

## 10. Tái lập triển khai bằng digest

Một quy trình pin digest có thể được thực hiện như sau:

1. Pull image bằng tag đã chọn từ registry đáng tin cậy.
2. Dùng `docker image inspect --format '{{json .RepoDigests}}' IMAGE` để xem repository digest mà engine ghi nhận.
3. Xác minh digest đó đúng **registry, repository, manifest/index và platform** muốn triển khai.
4. Ghi tham chiếu dạng `repository@sha256:digest-thực-tế` vào Dockerfile/Compose/manifest phát hành.
5. Khi cần bản vá mới, chạy quy trình đánh giá image mới rồi **cập nhật digest có chủ đích**.

Ví dụ cấu hình Compose có **placeholder không thực thi nguyên xi**:

~~~yaml
services:
  api:
    image: registry.example.internal/team/api@sha256:<digest-hex-thuc-te>
    restart: unless-stopped
~~~

Ví dụ Dockerfile cũng có thể pin base image:

~~~dockerfile
# Thay bằng digest đã được xác minh, không dùng nguyên placeholder
FROM alpine@sha256:<digest-hex-thuc-te>
WORKDIR /app
COPY . /app
CMD ["sh"]
~~~

Digest đảm bảo đối tượng được truy xuất có hash tương ứng, **không tự xác nhận ai đã xuất bản**, image đã được quét lỗ hổng hay image có chứa secret không. Muốn quản lý chuỗi cung ứng, cần thêm bước xác thực publisher/chữ ký hoặc provenance, kiểm tra SBOM và chính sách cập nhật bản vá.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách kiểm chứng / khắc phục |
| --- | --- | --- |
| `pull access denied` hoặc `repository does not exist` | Sai repository/namespace, registry riêng, thiếu quyền hoặc credentials. | Xác minh tên image, registry, `docker login` với tài khoản có quyền. |
| `manifest unknown` hoặc `not found` | Tag/digest không tồn tại ở repository đó, đã bị thay đổi hoặc bị xóa. | Kiểm tra tên và manifest/digest qua registry đáng tin cậy. |
| `no matching manifest for linux/arm64...` | Registry thiếu image dành cho platform của engine. | Kiểm tra manifest/platform; chọn image hỗ trợ hoặc build đúng platform. |
| `exec format error` khi chạy container | Binary/architecture không tương thích với host/runtime; cũng có thể do định dạng executable/shebang. | Inspect `Os`/`Architecture`, binary, platform và hỗ trợ giả lập. |
| `unauthorized: authentication required` | Chưa xác thực hoặc token hết hạn/sai scope. | Kiểm tra credential helper, quyền pull, chính sách registry. |
| `x509: certificate signed by unknown authority` | Docker daemon không tin CA của registry hoặc cấu hình TLS sai. | Thiết lập CA/tin cậy registry đúng chính sách; không tắt xác minh TLS tùy tiện. |
| `i/o timeout`, `context deadline exceeded` | DNS/proxy/firewall/đường mạng hoặc registry chậm. | Kiểm tra mạng của Docker Engine, proxy daemon, DNS, registry và retries. |
| `no space left on device` | Disk/image store đầy, các layer/cache chiếm chỗ. | `docker system df --verbose`, metrics host; dọn dữ liệu có kế hoạch. |
| Pull thành công nhưng `docker image ls` không thấy ở local | Pull đã chạy qua context khác hoặc daemon khác. | `docker context show`, `docker info`, lệnh có `--context` hay `DOCKER_HOST` không. |
| `image inspect` báo `No such image` | Image chưa nằm trong image store đích, gõ sai tag/digest, hoặc chỉ có trong registry. | `docker image ls`, kiểm tra context, pull theo đúng tham chiếu. |
| Hai máy có cùng tag nhưng image ID khác | Tag thay đổi theo thời gian hoặc hai máy pull platform khác nhau. | So sánh `RepoDigests`, platform, image config ID và thời điểm pull. |
| `RepoDigests` trống sau build local | Image chưa được pull/push với digest registry được ghi nhận. | Không tự tạo digest giả; nếu cần tham chiếu registry hãy push/pull và xác minh. |
| Image lớn hơn dự tính | Layer dư thừa, file nặng bị xóa ở layer sau, cache, base image. | `docker image history`, inspect layer, kiểm tra Dockerfile và BuildKit. |

### Quy trình xử lý có thứ tự

1. **Xác định daemon**: `docker context show`, `docker info`, đặc biệt khi có môi trường local/staging/production.
2. **Xác định tham chiếu chính xác**: registry, namespace, repository, tag hay digest và platform.
3. **Phân biệt lỗi kết nối với lỗi nội dung**: thông báo TLS/network/auth so với `manifest unknown` hoặc lỗi platform.
4. **Xem image đã nằm trong store chưa**: `docker image ls`, `docker image inspect`.
5. **Quan sát và lưu bằng chứng**: image ID, RepoDigests, platform, log CLI, thông tin registry.
6. **Sửa đúng tầng**: credentials, CA/proxy, tên image, platform hoặc cách build; tránh sửa rộng quyền Docker Engine chỉ để chạy được một lệnh pull.

## 12. Giới hạn của ba lệnh khi kiểm tra bảo mật

Ba lệnh `pull`, `image ls`, `image inspect` rất hữu ích cho **tính sẵn có và nhận dạng image**, nhưng phạm vi của chúng có giới hạn.

**Chúng cho biết:** image có được tải về không; tên/tag/digest nào được ghi nhận; image ID, kiến trúc, các lớp DiffID và cấu hình metadata mặc định.

**Chúng không tự chứng minh:**

- Image không có CVE, malware hoặc secret trong filesystem layers.
- Image do đúng publisher mong đợi tạo ra hoặc chữ ký chuỗi cung ứng hợp lệ.
- Base image đã cập nhật bản vá mới nhất hay các package đang tương thích.
- Một container cụ thể đã bật user namespace, read-only rootfs, seccomp hoặc có quyền runtime đúng.
- Ứng dụng chạy thành công hay các endpoint thật sự sẵn sàng phục vụ.

Để tiến tới vận hành an toàn, nên kết hợp công cụ quét image, kiểm tra SBOM/provenance, chính sách nguồn image, CI/CD kiểm thử và cấu hình runtime theo quyền tối thiểu. Đối với Dockerfile/BuildKit, metadata image là bước đầu để kiểm tra size, cache và các thành phần được đóng gói.

## 13. Bài tập tự kiểm tra

**Câu 1.** Bạn chạy `docker pull nginx` mà không ghi tag. Docker chọn tag nào? Có chắc đó là bản phát hành mới nhất theo số phiên bản không?

*Gợi ý:* Docker chọn tag `latest` mặc định. Đây chỉ là tên tag do publisher quản lý, không đảm bảo mới nhất hoặc an toàn nhất.

**Câu 2.** `docker image ls` hiển thị hai dòng `alpine:3.21` và `alpine:lab-image-inspect` có cùng IMAGE ID. Có nghĩa đã chiếm gấp đôi dung lượng không?

*Gợi ý:* Không. Hai tag có thể cùng trỏ đến một image config và cùng layer; cộng cột SIZE sẽ đếm trùng.

**Câu 3.** Trường `RootFS.Layers` có một SHA-256 khác `Id`. Đây có phải image bị lỗi integrity không?

*Gợi ý:* Không. `Id` thường là digest của image config; `RootFS.Layers` chứa các DiffID của lớp filesystem chưa nén. Đó là những đối tượng khác nhau.

**Câu 4.** Một developer pull image qua context staging nhưng không thấy image trên laptop. Điều gì cần kiểm tra đầu tiên?

*Gợi ý:* Image store nằm trên Docker Engine được context chọn. Kiểm tra `docker context show` và liệt kê image trên đúng daemon.

**Câu 5.** `docker image inspect` hiển thị `ExposedPorts={"8080/tcp":{}}`. Có thể kết luận cổng 8080 đang mở ra Internet không?

*Gợi ý:* Không. Đây là metadata image; cần inspect container/runtime network và port binding để xác nhận.

**Câu 6.** Một registry cập nhật tag `stable` từ image A sang image B. Hai máy pull tag `stable` ở hai thời điểm có thể chạy image khác nhau không?

*Gợi ý:* Có. Tag là tham chiếu có thể thay đổi. Pin digest và xác minh platform giúp tái lập nội dung.

**Câu 7.** Vì sao không nên dùng `docker image prune -a` chỉ để xóa một tag lab?

*Gợi ý:* `prune -a` có phạm vi dọn dẹp rộng, có thể xóa image không được container tham chiếu dù vẫn cần cho rollback hoặc build. Dùng `docker image rm alpine:lab-image-inspect` chỉ xóa tag thực hành.

**Câu 8.** Image được pull theo digest thì có bảo đảm không chứa CVE?

*Gợi ý:* Không. Digest xác định nội dung, không đánh giá tính an toàn. Cần quét, kiểm tra nguồn gốc và cập nhật khi có bản vá.

## 14. Tổng kết kiến thức

Trong Docker, **`pull` đưa nội dung image từ registry về image store của Docker Engine đang chọn**; **`image ls` trả lời image/tag nào hiện có và cho khả năng lọc/liệt kê**; còn **`image inspect` cho metadata chi tiết về danh tính, platform, cấu hình khởi chạy và lớp filesystem**. Không lẫn image với container, hoặc image ID với digest registry và DiffID của layer.

Khi triển khai thực tế, hãy kết hợp ba lệnh trong một chuỗi thao tác có bằng chứng: xác định đúng engine → pull đúng tham chiếu → liệt kê xác nhận → inspect metadata → kiểm tra thêm tính tương thích và bảo mật. Đây là nền tảng để xây dựng Dockerfile, tối ưu bản dựng BuildKit, cấu hình Compose và quản trị image an toàn trong nhiều môi trường.

## Tài liệu tham khảo chính thức

- [Docker Docs — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): cú pháp pull, tag, digest và platform.
- [Docker Docs — docker image ls](https://docs.docker.com/reference/cli/docker/image/ls/): liệt kê, filter, digest, định dạng.
- [Docker Docs — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): metadata image, định dạng Go template và tùy chọn platform.
- [Docker Docs — docker image history](https://docs.docker.com/reference/cli/docker/image/history/): lịch sử image và thông tin layer.
- [Docker Docs — docker system df](https://docs.docker.com/reference/cli/docker/system/df/): thống kê dung lượng Docker.
- [Docker Docs — Docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): repository, tag và tham chiếu image.
