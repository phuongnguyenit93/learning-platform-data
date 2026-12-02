# Đọc metadata bằng docker image inspect và lịch sử bằng docker history

Khi nhận một container image để triển khai, chỉ nhìn tên và tag chưa đủ để biết image thực sự chứa gì. Cần kiểm tra hệ điều hành, kiến trúc, digest, cấu hình mặc định, filesystem layer và các bước đã tạo nên image. Docker cung cấp hai lệnh hữu ích cho việc này: **docker image inspect** đọc metadata của image, còn **docker history** hiển thị lịch sử các thay đổi được ghi nhận trong quá trình tạo image.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này hướng dẫn đọc kết quả của hai lệnh để xác định image đang có trên máy, hiểu cấu hình khi khởi chạy, xem layer và tìm nguyên nhân khiến image lớn hoặc có hành vi không mong muốn.

## 1. Chuẩn bị image để quan sát

Các lệnh inspect và history đọc image trong kho cục bộ của Docker Engine. Nếu image chưa có trên máy, hãy pull trước:

~~~bash
docker pull alpine:3.20
~~~

Kiểm tra image đã có trong kho:

~~~bash
docker image ls alpine
~~~

Sau đó có thể dùng tag, image ID hoặc một reference hợp lệ để tra cứu. Tag như **alpine:3.20** giúp chọn phiên bản thuận tiện, nhưng có thể được cập nhật. Khi cần ghi nhận chính xác nội dung đã kiểm tra, hãy lưu cả image ID và RepoDigest mà Docker hiển thị.

## 2. Đọc metadata tổng thể bằng docker image inspect

Lệnh cơ bản:

~~~bash
docker image inspect alpine:3.20
~~~

Docker trả về một mảng JSON, mỗi phần tử mô tả một image được yêu cầu. Khi chỉ inspect một image, kết quả thường là mảng có một object. Dùng JSON đầy đủ giúp xem metadata mà CLI không hiển thị trong bảng rút gọn.

Một số trường cấp cao thường cần đọc:

| Trường | Nội dung | Cách sử dụng |
|---|---|---|
| **Id** | Image ID, thường là digest của image config | Định danh image cục bộ và so sánh giữa các lần build |
| **RepoTags** | Các repository/tag đang gắn với image trong kho cục bộ | Xem tên tham chiếu dễ đọc |
| **RepoDigests** | Các reference repository@digest đã ghi nhận | Truy vết nội dung được lấy từ registry |
| **Created** | Thời điểm tạo được ghi trong metadata | Hỗ trợ xác định tuổi image |
| **Os** | Hệ điều hành mục tiêu | Kiểm tra image có phù hợp môi trường chạy |
| **Architecture** | Kiến trúc CPU, ví dụ amd64 hoặc arm64 | Phát hiện image không phù hợp kiến trúc |
| **Variant** | Biến thể kiến trúc nếu có | Phân biệt một số nền tảng ARM |
| **Size** | Kích thước image theo cách Docker báo cáo | Ước lượng dung lượng lưu trữ cục bộ |
| **Config** | Cấu hình mặc định của image | Kiểm tra lệnh, user, biến môi trường, cổng và thư mục làm việc |
| **RootFS** | Thông tin các filesystem layer đã giải nén | Đọc DiffID của layer |
| **GraphDriver** | Metadata của storage driver đang quản lý image | Hỗ trợ chẩn đoán lưu trữ ở mức engine |

Kết quả inspect phản ánh image mà Docker Engine đang lưu cục bộ. Nó không phải là bản dump nguyên vẹn của OCI manifest trên registry. Khi cần kiểm tra raw manifest hoặc image index từ registry, có thể dùng công cụ chuyên dụng như Skopeo hoặc Crane.

## 3. Phân biệt Image ID, RepoDigest và DiffID

Ba loại định danh thường bị nhầm lẫn:

- **Image ID:** trường Id của inspect thường là SHA-256 của config JSON. Nó định danh cấu hình image và liên kết với RootFS DiffID.
- **RepoDigest:** reference dạng repository@sha256:... ghi nhận digest của nội dung được phân phối từ registry. Nó giúp truy vết image theo nội dung registry thay vì chỉ dựa vào tag.
- **RootFS.Layers:** danh sách DiffID của các layer ở dạng nội dung tar đã giải nén. Các giá trị này mô tả filesystem changes theo thứ tự.

Ví dụ đọc nhanh:

~~~bash
docker image inspect --format '{{.Id}}' alpine:3.20
docker image inspect --format '{{json .RepoTags}}' alpine:3.20
docker image inspect --format '{{json .RepoDigests}}' alpine:3.20
docker image inspect --format '{{json .RootFS.Layers}}' alpine:3.20
~~~

Image ID không phải lúc nào cũng bằng RepoDigest. RepoDigest có thể vắng mặt nếu image được build cục bộ và chưa được push/pull theo một repository digest. RootFS DiffID cũng không phải digest của blob nén trong manifest: blob digest được tính trên bytes được phân phối, còn DiffID được tính trên nội dung layer sau giải nén.

Khi so sánh hai image:

- Cùng image ID nghĩa là config bytes giống nhau; config còn tham chiếu đến danh sách DiffID.
- Cùng RepoDigest nghĩa là cùng nội dung manifest theo digest được ghi nhận.
- Cùng DiffID ở một vị trí cho biết nội dung layer đã giải nén tương ứng giống nhau, dù cách nén blob có thể khác.

Để xác định chính xác bản image được triển khai, nên ghi lại reference theo digest và kiểm tra platform. Không dùng tag thay cho digest trong hồ sơ phát hành có yêu cầu tái lập.

## 4. Đọc cấu hình mặc định trong trường Config

Phần **Config** cho biết các giá trị mặc định mà Docker sử dụng khi tạo container. Những trường thường cần kiểm tra:

| Trường | Ý nghĩa |
|---|---|
| **User** | User hoặc UID/GID mặc định chạy tiến trình |
| **WorkingDir** | Thư mục làm việc |
| **Entrypoint** | Chương trình hoặc lệnh chính |
| **Cmd** | Tham số hoặc lệnh mặc định kết hợp với Entrypoint |
| **Env** | Danh sách biến môi trường mặc định |
| **ExposedPorts** | Cổng được khai báo trong metadata image |
| **Volumes** | Đường dẫn được khai báo là mount point |
| **Labels** | Metadata dạng key/value |
| **Healthcheck** | Cấu hình kiểm tra tình trạng ứng dụng nếu được khai báo |

Có thể chỉ in một số trường thay vì toàn bộ JSON:

~~~bash
docker image inspect --format \
  'OS={{.Os}} ARCH={{.Architecture}} USER={{.Config.User}} WORKDIR={{.Config.WorkingDir}}' \
  alpine:3.20
~~~

Xem Entrypoint và Cmd:

~~~bash
docker image inspect --format \
  'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  alpine:3.20
~~~

Xem biến môi trường và cổng:

~~~bash
docker image inspect --format '{{json .Config.Env}}' alpine:3.20
docker image inspect --format '{{json .Config.ExposedPorts}}' alpine:3.20
~~~

Một số image không khai báo User, WorkingDir, Entrypoint hoặc Healthcheck. Giá trị rỗng hay null không nhất thiết là lỗi; cần hiểu hành vi mặc định của engine và mục đích image. Ví dụ, nếu User không được khai báo, Docker thường chạy tiến trình với user mặc định của image, thường là root. Đây là lý do nên kiểm tra và cấu hình user rõ ràng cho image ứng dụng.

### Entrypoint và Cmd

Entrypoint xác định chương trình chính. Cmd thường cung cấp lệnh hoặc tham số mặc định. Khi tạo container, các tùy chọn CLI có thể ghi đè Cmd hoặc thay đổi command được thực thi. Vì vậy, metadata image chỉ cho biết mặc định; lệnh thực tế của một container có thể khác nếu người vận hành truyền tham số khác.

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.20
ENTRYPOINT ["echo"]
CMD ["hello from image"]
~~~

Sau khi build image, inspect cho biết hai trường mặc định. Khi chạy image không truyền command, Docker kết hợp Entrypoint và Cmd để in thông báo mặc định. Nếu truyền đối số khác, đối số đó có thể thay Cmd:

~~~bash
docker run --rm my-echo-image "hello from command line"
~~~

### ExposedPorts không đồng nghĩa publish port

Trường ExposedPorts chỉ là metadata mô tả cổng mà ứng dụng dự kiến sử dụng. Nó không tự tạo ánh xạ cổng từ host vào container. Để publish, cần cấu hình khi chạy, ví dụ:

~~~bash
docker run -p 8080:80 my-web-image
~~~

Tương tự, trường Volumes trong image config mô tả đường dẫn mount point. Dữ liệu thực tế và nguồn lưu trữ được quyết định khi tạo container.

## 5. Đọc RootFS và danh sách layer

Trường **RootFS** thường có type và danh sách Layers. Ví dụ:

~~~bash
docker image inspect --format '{{json .RootFS}}' alpine:3.20
~~~

Danh sách RootFS.Layers chứa DiffID theo thứ tự áp dụng layer. DiffID xác định nội dung layer sau giải nén, không phải kích thước hoặc digest blob nén được tải từ registry.

Đếm số DiffID:

~~~bash
docker image inspect --format '{{len .RootFS.Layers}}' alpine:3.20
~~~

In từng DiffID trên một dòng:

~~~bash
docker image inspect --format '{{range .RootFS.Layers}}{{println .}}{{end}}' alpine:3.20
~~~

Số DiffID giúp hiểu image có bao nhiêu filesystem changes theo metadata. Không nên mặc định con số này bằng số dòng trong docker history: history có thể chứa các bước không tạo layer filesystem, còn cách công cụ build ghi lại lịch sử có thể khác nhau.

## 6. Đọc lịch sử tạo image bằng docker history

Lệnh cơ bản:

~~~bash
docker history alpine:3.20
~~~

Kết quả mặc định hiển thị các cột thường gặp:

| Cột | Ý nghĩa |
|---|---|
| **IMAGE** | ID hoặc tiền tố ID của layer/đối tượng lịch sử |
| **CREATED** | Thời gian tương đối kể từ khi bước được tạo |
| **CREATED BY** | Lệnh hoặc thông tin build được ghi nhận cho bước đó |
| **SIZE** | Kích thước thay đổi filesystem được gán cho bước |
| **COMMENT** | Ghi chú nếu có |

Lịch sử thường hiển thị từ bước mới nhất về bước cũ hơn. Đọc từ trên xuống giúp thấy những thay đổi gần nhất trước, còn đọc từ dưới lên giúp hình dung quá trình bắt đầu từ image nền.

Ví dụ, nếu một image được tạo bằng Dockerfile:

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
WORKDIR /app
COPY healthcheck.sh /app/healthcheck.sh
ENV APP_MODE=production
USER 10001
ENTRYPOINT ["/app/healthcheck.sh"]
~~~

History có thể cho thấy bước cài curl và copy tệp có SIZE khác 0, trong khi WORKDIR, ENV, USER hoặc ENTRYPOINT có thể hiển thị 0B vì chúng chủ yếu thay đổi metadata cấu hình. Cách hiển thị cụ thể phụ thuộc công cụ build và phiên bản engine.

## 7. Hiển thị đầy đủ và định dạng kết quả history

Docker thường rút gọn nội dung CREATED BY và ID để bảng dễ đọc. Dùng **--no-trunc** để xem đầy đủ hơn:

~~~bash
docker history --no-trunc alpine:3.20
~~~

Có thể tắt cách hiển thị thời gian và kích thước thân thiện cho con người:

~~~bash
docker history --human=false alpine:3.20
~~~

Để lấy các trường cần thiết trong định dạng riêng:

~~~bash
docker history --format \
  'ID={{.ID}} CREATED={{.CreatedAt}} SIZE={{.Size}} COMMAND={{.CreatedBy}}' \
  alpine:3.20
~~~

Nếu muốn xử lý bằng script, dùng định dạng JSON cho từng dòng khi template hỗ trợ hoặc kết hợp output có cấu trúc với công cụ phân tích. Không nên phân tích bảng căn cột bằng cách tách khoảng trắng vì CREATED BY có thể chứa nhiều từ và dấu cách.

## 8. Hiểu đúng ý nghĩa của CREATED BY và SIZE

Trường CREATED BY là thông tin lịch sử mà công cụ build ghi lại. Nó có thể phản ánh lệnh RUN, COPY hoặc một bước build khác, nhưng không phải lúc nào cũng là dòng Dockerfile nguyên bản. BuildKit, trình build khác, bước build được gộp và metadata lịch sử có thể làm nội dung hiển thị khác với câu lệnh người viết đã nhập.

SIZE biểu diễn thay đổi filesystem được gán cho mục lịch sử đó. Một số bước chỉ cập nhật metadata nên có thể là 0B. Không cộng các dòng history một cách máy móc rồi xem kết quả là kích thước truyền qua registry hoặc dung lượng đĩa chính xác:

- Image có thể chia sẻ layer với image khác, nên dung lượng lưu trữ thực tế phụ thuộc layer đã có trong image store.
- Kích thước blob nén trong registry khác với kích thước nội dung layer sau giải nén.
- Writable layer của container không được tính là layer của image.
- Các bước lịch sử có thể không tương ứng một-một với layer filesystem.
- Kích thước báo cáo còn phụ thuộc cách engine và storage driver biểu diễn dữ liệu.

Khi cần biết kích thước tổng thể mà Docker báo cho image, đọc trường Size từ inspect hoặc dùng bảng image ls. Khi cần xem mức thay đổi theo bước build, history là chỉ dấu hữu ích để tìm layer lớn, nhưng cần kết hợp với công cụ phân tích image khi cần số liệu chi tiết.

## 9. Kết hợp inspect và history để điều tra image

Hai lệnh bổ sung cho nhau:

| Câu hỏi | Lệnh nên dùng | Thông tin cần xem |
|---|---|---|
| Image có hỗ trợ đúng OS/CPU không? | **docker image inspect** | Os, Architecture, Variant |
| Image chạy bằng user nào? | **docker image inspect** | Config.User |
| Lệnh mặc định là gì? | **docker image inspect** | Config.Entrypoint, Config.Cmd |
| Image khai báo biến môi trường nào? | **docker image inspect** | Config.Env |
| Image có bao nhiêu DiffID? | **docker image inspect** | RootFS.Layers |
| Image có digest nào? | **docker image inspect** | Id, RepoDigests |
| Bước build nào thêm nhiều dữ liệu? | **docker history** | CreatedBy, Size |
| Có bước metadata 0B nào không? | **docker history** | CreatedBy, Size |
| Vì sao xóa file mà image vẫn lớn? | **docker history** | Các bước thêm/xóa ở layer khác nhau |
| Image có metadata cấu hình gì sau build? | **docker image inspect** | Config và RootFS |

Một quy trình điều tra có thể làm theo thứ tự:

1. Xác định đúng image bằng tag, ID hoặc digest.
2. Dùng inspect để kiểm tra OS, architecture, User, Entrypoint, Cmd, Env và RootFS.
3. Dùng history để tìm các bước tạo image có kích thước lớn hoặc lệnh không mong muốn.
4. Đối chiếu các bước history với cấu trúc Dockerfile và quy trình build đang sử dụng.
5. Nếu cần xác minh manifest hoặc blob từ registry, dùng công cụ OCI hoặc registry API để xem nội dung theo digest.
6. Nếu cần hiểu cấu hình thực tế của container đang chạy, inspect container thay vì chỉ inspect image.

## 10. Phân biệt inspect image và inspect container

Lệnh **docker image inspect** đọc metadata của image. Lệnh **docker container inspect** (hoặc **docker inspect** với tên container) đọc trạng thái và cấu hình của một container cụ thể.

Một container có thể được tạo với các giá trị ghi đè so với image:

~~~bash
docker run -d --name web-test \
  -e APP_MODE=testing \
  --user 10002 \
  alpine:3.20 sleep 600

docker image inspect alpine:3.20
docker container inspect web-test
~~~

Trong ví dụ, image có cấu hình mặc định, còn container được tạo với biến môi trường và user được truyền lúc chạy. Inspect image giúp biết mặc định được đóng gói; inspect container cho biết cấu hình áp dụng cho instance cụ thể cùng trạng thái, network settings, mounts và thông tin runtime.

Sau khi quan sát, xóa container thử nghiệm:

~~~bash
docker rm -f web-test
~~~

Khi điều tra lỗi ứng dụng, cần kiểm tra cả hai cấp. Image có thể khai báo lệnh đúng, nhưng container có thể bị ghi đè command, environment, user, mount hoặc network settings.

## 11. Tìm các vấn đề thường gặp từ kết quả inspect và history

| Dấu hiệu | Điều có thể suy ra | Bước kiểm tra tiếp theo |
|---|---|---|
| Architecture không khớp máy đích | Image được build cho nền tảng khác | Kiểm tra image index hoặc build đúng platform |
| Config.User rỗng hoặc root | Tiến trình có thể chạy với quyền cao | Xác định yêu cầu quyền và cân nhắc user không đặc quyền |
| Entrypoint/Cmd không như mong đợi | Image có thể khởi chạy sai chương trình hoặc tham số | Đối chiếu Dockerfile và command khi tạo container |
| Env chứa giá trị nhạy cảm | Secret có thể đã bị đóng gói vào image | Thay credential, loại bỏ secret khỏi build và phát hành image mới |
| History có bước cài package lớn | Package cache hoặc dependency có thể làm image tăng kích thước | Xem cách cài đặt, dọn cache trong cùng bước và cân nhắc multi-stage build |
| History có bước xóa file nhưng image vẫn lớn | File vẫn tồn tại trong layer trước | Tránh thêm file không cần thiết vào layer hoặc tạo image mới theo quy trình phù hợp |
| RepoDigests rỗng | Image có thể chưa gắn với digest registry | Kiểm tra nguồn image hoặc push/pull để có reference registry |
| RootFS có nhiều DiffID | Image có nhiều filesystem changes | Dùng history để tìm nguồn thay đổi; số DiffID không tự nói layer nào lớn |
| History chứa lệnh hoặc thông tin không mong muốn | Metadata lịch sử có thể để lộ chi tiết build | Rà soát build process và dữ liệu được đưa vào image |

History có thể chứa chuỗi lệnh build. Không đưa token, mật khẩu hoặc secret vào lệnh Dockerfile vì chúng có thể bị lưu trong metadata, layer hoặc cache. Dùng cơ chế secret của BuildKit hoặc hệ thống secret của pipeline cho dữ liệu nhạy cảm cần thiết trong quá trình build.

## 12. Ví dụ quy trình kiểm tra image trước khi phát hành

Với image ứng dụng đã build và gắn tag:

~~~bash
# Xem danh sách image và digest
docker image ls --digests orders-api

# Đọc metadata tổng thể
docker image inspect orders-api:1.4.2

# Kiểm tra platform và lệnh mặc định
docker image inspect --format \
  'OS={{.Os}} ARCH={{.Architecture}} USER={{.Config.User}} ENTRYPOINT={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  orders-api:1.4.2

# Xem filesystem DiffID
docker image inspect --format '{{json .RootFS.Layers}}' orders-api:1.4.2

# Đọc lịch sử đầy đủ
docker history --no-trunc orders-api:1.4.2
~~~

Sau khi đọc kết quả, xác nhận image chạy đúng platform, có user và command phù hợp, không chứa secret, có layer hợp lý và có digest truy vết được. Nếu cần kiểm tra hành vi thực tế, tạo container thử nghiệm với cấu hình gần production, đọc log và inspect container đó trước khi phát hành.

## 13. Checklist khi đọc metadata và lịch sử

Trước khi phê duyệt một image để triển khai, hãy xác nhận:

- Đã chọn đúng repository, tag hoặc image ID.
- Đã ghi lại RepoDigest nếu image có reference từ registry.
- OS, architecture và variant phù hợp với môi trường đích.
- User, WorkingDir, Entrypoint và Cmd đúng với mục đích ứng dụng.
- Env, Labels, ExposedPorts, Volumes và Healthcheck được hiểu đúng.
- Không có secret hoặc dữ liệu nhạy cảm trong metadata và lịch sử build.
- RootFS DiffID được hiểu đúng là định danh layer đã giải nén.
- History đã được đọc đầy đủ khi cần và các bước có kích thước lớn đã được giải thích.
- Không nhầm SIZE của history với dung lượng blob nén hoặc dung lượng lưu trữ thực tế.
- Đã phân biệt metadata mặc định của image với cấu hình runtime của container.

## Kết luận

**docker image inspect** cho biết metadata của image như ID, RepoTags, RepoDigests, OS, architecture, cấu hình mặc định và RootFS DiffID. **docker history** cho thấy các bước lịch sử được ghi nhận khi tạo image cùng thông tin lệnh và kích thước thay đổi. Đọc kết hợp hai kết quả giúp xác định image có phù hợp nền tảng, chạy đúng user và command, chứa layer nào lớn và có metadata bất thường hay không. Cần phân biệt image ID, registry digest và DiffID, đồng thời nhớ rằng history không phải bản sao chính xác của Dockerfile hay phép đo đầy đủ dung lượng registry. Khi cần biết cấu hình của instance đang chạy, hãy inspect chính container đó.
