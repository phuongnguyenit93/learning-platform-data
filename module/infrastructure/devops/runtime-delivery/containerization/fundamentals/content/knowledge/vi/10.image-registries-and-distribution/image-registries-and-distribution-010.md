# Lưu chuyển image bằng archive khi không truy cập được registry

Trong chương **Registry và phân phối image có kiểm soát**, registry là cách phổ biến để lưu trữ và phân phối container image. Tuy nhiên, có những môi trường không thể truy cập registry do mạng bị cô lập, chính sách bảo mật, kết nối gián đoạn hoặc hệ thống triển khai nằm trong vùng mạng riêng. Khi đó, có thể đóng gói image thành archive, chuyển file qua một kênh được phép rồi nạp archive vào image store ở máy đích.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào quy trình lưu image bằng archive, chuyển giao offline, nạp image ở môi trường đích và xác minh tính toàn vẹn trước khi triển khai.

Sau bài học, người học có thể:

- Giải thích khi nào cần chuyển image bằng archive thay vì pull/push registry.
- Dùng **docker image save** để đóng gói image và các layer cần thiết.
- Dùng **docker image load** để nạp archive vào Docker image store.
- Nén, truyền và kiểm tra checksum của archive.
- Phân biệt image archive với container filesystem export.
- Nhận biết giới hạn về kiến trúc CPU, tag, digest, metadata và dữ liệu volume.
- Bảo vệ archive và xác minh nguồn gốc image trong quy trình chuyển giao.

## 1. Khi nào cần lưu chuyển image bằng archive?

Thông thường, máy build đẩy image lên registry và máy triển khai tải image xuống:

~~~text
Máy build -> Registry -> Máy triển khai
~~~

Quy trình này thuận tiện khi hai phía có thể kết nối tới registry và có cơ chế xác thực phù hợp. Archive hữu ích trong các trường hợp:

- Môi trường production không có kết nối Internet.
- Data center hoặc mạng OT/edge được cô lập.
- Máy đích chỉ nhận file qua phương tiện chuyển giao được kiểm soát.
- Kết nối tới registry không ổn định hoặc bị chặn bởi firewall.
- Cần chuyển một phiên bản image đã được phê duyệt vào vùng mạng kín.
- Cần lưu snapshot image để phục vụ triển khai hoặc khôi phục trong tương lai.

Quy trình archive có dạng:

~~~text
Máy có image -> Archive -> Kênh chuyển file -> Máy đích -> Image store
~~~

Archive thay thế bước pull/push qua registry trong lần chuyển giao đó. Nó không thay thế hoàn toàn registry như một hệ thống quản lý phiên bản, phân quyền, retention, replication và audit. Khi số lượng image hoặc tần suất phát hành tăng, cần cân nhắc registry nội bộ hoặc cơ chế phân phối artifact có kiểm soát.

## 2. Image archive chứa những gì?

Container image được tạo từ cấu hình image và các layer filesystem. Khi lưu image thành archive, Docker đóng gói các thành phần cần để nạp lại image, bao gồm:

- Manifest mô tả image và các layer được tham chiếu.
- Cấu hình image, ví dụ entrypoint, command, environment, user và working directory.
- Các layer filesystem.
- Thông tin tag được lưu trong archive.

Lệnh **docker image save** lưu image cùng các layer cha cần thiết. Vì vậy, máy đích không cần tải lại những layer đó từ registry khi nạp archive.

Archive image không phải bản sao toàn bộ trạng thái của một container đang chạy. Nó không tự bao gồm:

- Writable layer phát sinh từ các thay đổi sau khi container được tạo.
- Nội dung volume hoặc bind mount.
- Network, port mapping hoặc cấu hình runtime của container.
- Tiến trình, memory, socket và trạng thái đang chạy.
- Secret được cấp riêng lúc triển khai.
- Log do container tạo ra nếu log không nằm trong image.

Nếu ứng dụng lưu dữ liệu trong named volume, cần sao lưu volume theo quy trình riêng. Không thể dùng **docker image save** để sao lưu dữ liệu nghiệp vụ trong volume.

## 3. Lưu image bằng docker image save

Giả sử máy build đã có image:

~~~bash
docker image ls
~~~

Đặt tag rõ ràng trước khi lưu:

~~~bash
docker image tag myapp:build-42 registry.internal.example/team/myapp:1.4.2
~~~

Tag này giúp máy đích nhận được tên image nhất quán với cách triển khai. Nếu không cần registry reference, có thể dùng một tag nội bộ như **myapp:1.4.2**.

Lưu một image thành archive:

~~~bash
docker image save --output myapp-1.4.2.tar registry.internal.example/team/myapp:1.4.2
~~~

Hoặc dùng dạng rút gọn:

~~~bash
docker save -o myapp-1.4.2.tar myapp:1.4.2
~~~

Hai lệnh đều tạo archive image ở định dạng Docker archive để dùng với **docker image load**. Archive là file tar; nó chứa image và các layer cần thiết, không phải một file root filesystem phẳng.

Có thể lưu nhiều image trong cùng một archive:

~~~bash
docker image save -o release-bundle.tar \
  myapp:1.4.2 \
  worker:2.7.0 \
  redis:7.4
~~~

Việc gộp nhiều image có thể giảm số lần chuyển file khi máy đích cần một bộ image cho cùng đợt triển khai. Tuy nhiên, archive lớn sẽ khó truyền lại từng phần khi chỉ một image thay đổi. Hãy chọn cách đóng gói phù hợp với quy mô release.

Kiểm tra archive đã tạo:

~~~bash
ls -lh myapp-1.4.2.tar
sha256sum myapp-1.4.2.tar
~~~

Lệnh đầu xem kích thước file; lệnh thứ hai tạo checksum SHA-256 để đối chiếu sau khi chuyển. Checksum cần được truyền qua một kênh tin cậy hoặc được ký để có thể xác minh nguồn gốc.

## 4. Nén archive để giảm dung lượng truyền

Archive tar có thể lớn. Có thể nén bằng gzip:

~~~bash
docker image save myapp:1.4.2 | gzip -c > myapp-1.4.2.tar.gz
~~~

Lệnh trên truyền dữ liệu từ stdout của **docker image save** qua gzip rồi ghi file nén. Nó không cần tạo một file tar trung gian chưa nén.

Kiểm tra kích thước:

~~~bash
ls -lh myapp-1.4.2.tar.gz
gzip -t myapp-1.4.2.tar.gz
sha256sum myapp-1.4.2.tar.gz
~~~

**gzip -t** kiểm tra cấu trúc luồng nén có hợp lệ hay không. Nó không xác minh image có đúng nguồn phát hành hay không.

Khi máy đích nhận archive gzip, có thể giải nén thành luồng rồi nạp trực tiếp:

~~~bash
gzip -dc myapp-1.4.2.tar.gz | docker image load
~~~

Hoặc giải nén thành file tar trước:

~~~bash
gzip -dc myapp-1.4.2.tar.gz > myapp-1.4.2.tar
docker image load --input myapp-1.4.2.tar
~~~

Giải nén thành file trung gian cần thêm dung lượng lưu trữ. Nạp trực tiếp qua pipe phù hợp khi máy đích có đủ khả năng xử lý luồng và không cần giữ file tar chưa nén.

## 5. Chuyển archive sang máy đích

Archive có thể được chuyển qua phương tiện hoặc giao thức truyền file được tổ chức cho phép:

- Ổ lưu trữ rời đã được kiểm soát và quét theo chính sách.
- SFTP hoặc SCP qua kênh SSH được xác thực.
- Máy trung gian trong vùng mạng được phê duyệt.
- Kho artifact nội bộ có hỗ trợ file lớn.
- Quy trình chuyển file một chiều vào mạng cô lập.

Ví dụ dùng SCP:

~~~bash
scp myapp-1.4.2.tar.gz deploy@node-offline:/srv/image-import/
~~~

Ví dụ này dùng kết nối SSH tới máy đích; nó không yêu cầu registry. Nếu môi trường hoàn toàn không có kết nối mạng, hãy dùng phương tiện chuyển file offline đã được phê duyệt.

Khi chuyển file, cần bảo đảm:

1. Máy nhận có đủ dung lượng cho archive và image sau khi nạp.
2. File được đặt trong thư mục chỉ người có quyền triển khai mới truy cập.
3. Kênh chuyển file bảo vệ tính toàn vẹn và tính bí mật khi cần.
4. Checksum được đối chiếu sau khi nhận.
5. Có thông tin release, tag, digest hoặc mã phiên bản đi cùng archive.

Không nên chỉ dựa vào tên file như **myapp-latest.tar.gz** để xác định phiên bản. Tên file có thể bị đổi hoặc trùng; cần đối chiếu metadata và checksum.

## 6. Nạp archive bằng docker image load

Trên máy đích, nạp archive tar:

~~~bash
docker image load --input myapp-1.4.2.tar
~~~

Hoặc dùng stdin:

~~~bash
cat myapp-1.4.2.tar | docker image load
~~~

Với archive gzip, cách tương thích rõ ràng là giải nén qua pipe:

~~~bash
gzip -dc myapp-1.4.2.tar.gz | docker image load
~~~

Docker đọc archive, khôi phục image cùng tag có trong archive vào image store cục bộ. Lệnh **load** không khởi chạy container và không tạo volume hay network.

Kiểm tra image đã nạp:

~~~bash
docker image ls
docker image inspect myapp:1.4.2
~~~

Xem ID, hệ điều hành và kiến trúc:

~~~bash
docker image inspect \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}' \
  myapp:1.4.2
~~~

Nếu archive có nhiều image, kiểm tra từng tag cần dùng. Nếu tag mong muốn không xuất hiện, xem lại các reference đã đưa vào lệnh save và danh sách tag có trong archive.

## 7. Xác minh tính toàn vẹn và đúng image sau khi chuyển

Có nhiều lớp xác minh khác nhau. Không nên xem một phép kiểm tra là đủ cho mọi mục tiêu.

### Kiểm tra checksum của file archive

Trên máy nguồn:

~~~bash
sha256sum myapp-1.4.2.tar.gz
~~~

Trên máy đích:

~~~bash
sha256sum myapp-1.4.2.tar.gz
~~~

Hai giá trị phải giống nhau. Có thể tạo file checksum:

~~~bash
sha256sum myapp-1.4.2.tar.gz > myapp-1.4.2.tar.gz.sha256
~~~

Sau khi chuyển cả archive và file checksum qua kênh tin cậy:

~~~bash
sha256sum -c myapp-1.4.2.tar.gz.sha256
~~~

Checksum xác nhận file nhận được trùng với file được dùng để tạo checksum. Nếu kẻ tấn công có thể thay cả archive và checksum, checksum không chứng minh được nguồn phát hành. Với yêu cầu xác thực nguồn gốc, cần chữ ký số hoặc một kênh phân phối metadata đáng tin cậy.

### So sánh image ID

Có thể lấy image ID ở máy nguồn và máy đích:

~~~bash
docker image inspect --format '{{.Id}}' myapp:1.4.2
~~~

Nếu cùng một image được lưu và nạp mà không thay đổi, image ID thường giữ nguyên vì ID được tính từ cấu hình image. So sánh image ID giúp phát hiện việc nạp nhầm image hoặc tag trỏ tới nội dung khác.

Image ID là digest của cấu hình image, không đồng nghĩa với digest của manifest trong registry. Không nên gọi hai giá trị này là một loại digest.

### Kiểm tra nền tảng và chạy thử

~~~bash
docker image inspect \
  --format '{{.Os}}/{{.Architecture}}' \
  myapp:1.4.2

docker run --rm --pull=never myapp:1.4.2 --version
~~~

Lệnh đầu kiểm tra hệ điều hành và kiến trúc được ghi trong image. Lệnh sau yêu cầu Docker không pull image từ registry trên những phiên bản hỗ trợ tùy chọn này; nó chạy thử command của image với tham số bổ sung. Điều chỉnh command theo ứng dụng thực tế.

Image load thành công chưa bảo đảm ứng dụng chạy được trên host đích. Cần kiểm tra kiến trúc CPU, runtime, cấu hình, secret, volume, network và dependency bên ngoài trước khi triển khai.

## 8. Phân biệt docker image save/load với docker export/import

Hai cặp lệnh có mục tiêu khác nhau:

| Lệnh | Đầu vào/đầu ra | Nội dung chính |
|---|---|---|
| **docker image save** | Image -> archive | Đóng gói image, cấu hình, manifest, layer và tag |
| **docker image load** | Archive -> image store | Khôi phục image từ archive |
| **docker container export** | Container -> tar filesystem | Xuất filesystem của container thành một cây file phẳng |
| **docker image import** | Tar filesystem -> image mới | Tạo image mới từ filesystem archive |

Ví dụ **docker container export**:

~~~bash
docker container export --output container-rootfs.tar my-running-container
~~~

Lệnh này xuất filesystem của container, không giữ nguyên lịch sử layer, cấu hình image, tag và các metadata build như image archive. Nó cũng không bao gồm nội dung của volume được mount vào container.

Tạo image từ filesystem export:

~~~bash
docker image import container-rootfs.tar imported-app:1.0
~~~

Image được import là image mới từ filesystem. Các thông tin như ENTRYPOINT, CMD, USER, ENV và lịch sử build không tự khôi phục đầy đủ như khi dùng save/load; cần cấu hình lại nếu muốn.

Nếu mục tiêu là chuyển một image đã build để triển khai ở máy khác, dùng **save/load**. Chỉ dùng **export/import** khi chủ đích là xuất filesystem container và chấp nhận tạo image mới với metadata khác.

## 9. Archive image không phải bản sao lưu container và volume

Một image là mẫu bất biến để tạo container. Container có thể có writable layer riêng và mount các nguồn dữ liệu bên ngoài. Các thành phần này có vòng đời khác nhau.

Ví dụ:

~~~text
Image myapp:1.4.2
  ├── filesystem và metadata của image
  └── dùng để tạo container

Container app-01
  ├── writable layer riêng
  ├── volume app-data
  ├── bind mount /etc/myapp
  └── network và runtime configuration
~~~

Lệnh save chỉ đóng gói image. Nếu cần chuyển cả ứng dụng có trạng thái, phải lập kế hoạch riêng:

- Lưu image bằng save/load.
- Sao lưu volume bằng công cụ phù hợp với loại dữ liệu.
- Lưu cấu hình triển khai, network, port mapping và biến môi trường không nhạy cảm.
- Cấp lại secret qua secret manager hoặc kênh an toàn ở máy đích.
- Bảo đảm dữ liệu nhất quán trước khi sao lưu, nhất là với database đang ghi.

Không nên coi một archive image là bản backup hoàn chỉnh của hệ thống đang chạy.

## 10. Chú ý kiến trúc CPU và image đa nền tảng

Container image có metadata nền tảng như OS và architecture. Ví dụ phổ biến:

- **linux/amd64** cho hệ thống x86-64.
- **linux/arm64** cho hệ thống ARM 64-bit.

Một image chạy trên máy build amd64 chưa chắc chạy được trên máy đích arm64. Trước khi lưu archive, cần xác định nền tảng đích và bảo đảm image tương ứng đã được build hoặc tải về.

Kiểm tra image cục bộ:

~~~bash
docker image inspect \
  --format '{{.Os}}/{{.Architecture}}' \
  myapp:1.4.2
~~~

Với image đa nền tảng, một tag trong registry có thể tham chiếu tới manifest list hoặc OCI index chứa nhiều platform. Khả năng save/load và cách image store biểu diễn nhiều platform phụ thuộc phiên bản Docker Engine, image store và công cụ build. Không nên giả định một lệnh save trên mọi môi trường luôn mang theo mọi biến thể kiến trúc.

Nếu cần chuyển nhiều platform offline:

1. Xác định các platform đích.
2. Dùng builder hoặc công cụ image hỗ trợ xuất multi-platform, chẳng hạn OCI archive.
3. Xác minh archive thực sự chứa các manifest/platform cần thiết.
4. Kiểm tra công cụ ở máy đích hỗ trợ định dạng và multi-platform index đó.
5. Thử nạp và chạy từng platform trong môi trường tương ứng.

Buildx có thể xuất image theo định dạng OCI:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --output type=oci,dest=myapp-multi.oci.tar \
  .
~~~

Đây là OCI image archive, khác với Docker archive được tạo bằng **docker image save**. Không mặc định rằng mọi công cụ **docker load** hoặc image store cũ đều xử lý giống nhau; hãy chọn công cụ nhập phù hợp và kiểm thử trước khi dùng trong quy trình phát hành.

## 11. Định dạng Docker archive và OCI archive

Hai định dạng có liên quan nhưng không nên xem là đồng nhất:

- **Docker image archive** thường được tạo bằng **docker image save** và nạp bằng **docker image load**.
- **OCI image layout/archive** tuân theo cấu trúc của Open Container Initiative, gồm layout metadata, index, manifest, config và blob.

Một số công cụ có thể chuyển đổi giữa các định dạng. Ví dụ, Skopeo hỗ trợ sao chép image giữa registry, Docker archive và OCI archive nếu phiên bản cùng transport tương ứng được cài đặt:

~~~bash
skopeo copy docker://registry.example.com/team/myapp:1.4.2 \
  oci-archive:myapp-1.4.2.oci.tar:myapp:1.4.2
~~~

Ở máy đích, có thể dùng Skopeo để đưa image từ OCI archive vào Docker daemon theo cú pháp transport được hỗ trợ:

~~~bash
skopeo copy oci-archive:myapp-1.4.2.oci.tar:myapp:1.4.2 \
  docker-daemon:myapp:1.4.2
~~~

Các transport và khả năng giữ multi-platform index phụ thuộc phiên bản công cụ. Hãy đọc trợ giúp của phiên bản đang dùng và thử nghiệm trên môi trường tương thích. Khi chỉ cần chuyển một image cục bộ giữa hai Docker Engine, save/load thường là con đường đơn giản nhất.

## 12. Bảo mật archive trong quá trình chuyển giao

Archive có thể chứa toàn bộ filesystem của image, bao gồm file cấu hình, binary, package và bất kỳ dữ liệu nào vô tình được đưa vào layer. Nếu build từng ghi token hoặc private key vào layer rồi xóa ở layer sau, archive vẫn có thể chứa dữ liệu nhạy cảm đó.

Trước khi phân phối:

- Kiểm tra Dockerfile và lịch sử layer để phát hiện credential bị đưa vào image.
- Quét image theo quy trình bảo mật của tổ chức.
- Không đưa file secret vào build context nếu không cần.
- Giới hạn quyền đọc archive ở máy nguồn, kho trung gian và máy đích.
- Dùng kênh truyền được xác thực và mã hóa khi archive chứa tài sản nội bộ.
- Xác minh checksum và chữ ký hoặc provenance nếu quy trình yêu cầu.
- Đặt thời hạn lưu trữ và dọn archive sau khi hết nhu cầu.

Checksum SHA-256 chỉ phát hiện thay đổi so với checksum đã tin cậy. Nó không chứng minh ai đã tạo image hoặc image có an toàn hay không. Để xác minh nguồn gốc, cần metadata release, chữ ký artifact hoặc cơ chế attestations phù hợp.

Một Docker archive cũng không nhất thiết chứa mọi chữ ký, SBOM, provenance hoặc OCI referrer gắn với image trong registry. Nếu tổ chức dùng các bằng chứng này để phê duyệt release, hãy xuất và chuyển chúng riêng theo quy trình, sau đó xác minh ở môi trường đích.

## 13. Quy trình chuyển image offline có kiểm soát

Có thể chuẩn hóa quy trình thành các bước sau:

1. **Chọn image:** xác định repository, tag, digest hoặc image ID đã được phê duyệt.
2. **Kiểm tra nguồn:** xác minh image đã build và quét theo quy trình của tổ chức.
3. **Chuẩn bị tag:** đặt tag phát hành ổn định, tránh dùng tên mơ hồ như latest.
4. **Lưu archive:** dùng docker image save hoặc công cụ xuất OCI phù hợp.
5. **Nén và checksum:** tạo file nén nếu cần, tính SHA-256 cho đúng file sẽ chuyển.
6. **Đóng gói metadata:** kèm mã release, platform, checksum và chữ ký/provenance nếu có.
7. **Chuyển giao:** dùng phương tiện hoặc kênh truyền đã được phê duyệt.
8. **Xác minh ở máy đích:** đối chiếu checksum trước khi nạp.
9. **Nạp image:** dùng docker image load hoặc công cụ tương thích định dạng.
10. **Kiểm tra image:** xác minh tag, image ID, OS/architecture và cấu hình.
11. **Kiểm tra triển khai:** bảo đảm secret, volume, network và cấu hình runtime được cấp riêng.
12. **Ghi nhận:** lưu lại người chuyển, thời điểm, checksum và phiên bản đã nạp.

Quy trình này giúp tách bạch tính toàn vẹn của file, tính xác thực nguồn phát hành và tính sẵn sàng của ứng dụng. Ba mục tiêu cần các phép kiểm tra khác nhau.

## 14. Thực hành: chuyển một image qua archive

Giả sử máy **build-node** có image **catalog-api:2.3.1** và máy **deploy-node** không thể truy cập registry. Hai máy có thể trao đổi file qua một phương tiện được phê duyệt.

### Bước 1: Kiểm tra image ở máy nguồn

~~~bash
docker image inspect \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}' \
  catalog-api:2.3.1
~~~

Ghi lại image ID và platform để đối chiếu ở máy đích.

### Bước 2: Lưu và nén image

~~~bash
docker image save catalog-api:2.3.1 | gzip -c > catalog-api-2.3.1.tar.gz
sha256sum catalog-api-2.3.1.tar.gz > catalog-api-2.3.1.tar.gz.sha256
gzip -t catalog-api-2.3.1.tar.gz
~~~

### Bước 3: Chuyển file

Chuyển cả archive và file checksum sang thư mục nhận trên **deploy-node** bằng kênh được phép. Nếu dùng phương tiện offline, bảo vệ thiết bị và file theo chính sách dữ liệu nội bộ.

### Bước 4: Xác minh và nạp ở máy đích

~~~bash
sha256sum -c catalog-api-2.3.1.tar.gz.sha256
gzip -dc catalog-api-2.3.1.tar.gz | docker image load
~~~

Không nạp archive nếu checksum không khớp. Hãy yêu cầu chuyển lại từ nguồn đáng tin cậy và điều tra nguyên nhân sai lệch.

### Bước 5: Đối chiếu image

~~~bash
docker image inspect \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}' \
  catalog-api:2.3.1
docker image ls catalog-api
~~~

So sánh image ID và platform với thông tin ghi ở máy nguồn. Nếu tag không có hoặc ID khác, dừng triển khai và kiểm tra lại archive cùng nguồn phát hành.

### Bước 6: Chạy thử không pull

~~~bash
docker run --rm --pull=never catalog-api:2.3.1 --version
~~~

Điều chỉnh tham số theo ứng dụng. Nếu ứng dụng cần cấu hình hoặc dependency bên ngoài, cung cấp chúng bằng cơ chế triển khai đã được phê duyệt. Lệnh chạy thử chỉ xác nhận command được chọn hoạt động trong môi trường đó, không thay thế kiểm thử tích hợp.

## 15. Những nhầm lẫn thường gặp

**“docker image save là bản sao lưu container đang chạy.”** Save đóng gói image. Writable layer, volume, network và trạng thái tiến trình không được sao lưu cùng.

**“docker image load khởi chạy ứng dụng.”** Load chỉ nạp image vào image store. Cần tạo container bằng docker run hoặc hệ thống điều phối.

**“docker export tương đương docker save.”** Export tạo archive filesystem container đã flatten; save giữ cấu trúc image, layer và metadata cần để load lại image.

**“Đổi tên file archive là đổi tag image.”** Tên file archive không quyết định tag. Tag được lưu trong metadata của image archive và có thể kiểm tra sau khi load.

**“Checksum đúng chứng minh image đến từ nhà phát hành tin cậy.”** Checksum chỉ xác nhận file trùng với checksum đã nhận. Muốn xác thực nguồn, cần checksum qua kênh tin cậy hoặc chữ ký số/provenance.

**“Một archive luôn chạy được trên mọi kiến trúc.”** Image có OS và architecture cụ thể. Phải kiểm tra platform của image với máy đích và cách archive lưu nhiều platform.

**“Archive image chứa cả secret và dữ liệu volume theo runtime.”** Archive có thể chứa file đã bị đóng gói vào layer, kể cả secret vô tình bị ghi. Volume và secret runtime được quản lý riêng; save không sao lưu volume.

**“OCI archive và Docker archive luôn thay thế cho nhau.”** Hai định dạng có cấu trúc khác nhau. Cần dùng công cụ nhập/xuất tương thích và xác minh kết quả.

## 16. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Máy build và máy production không thể truy cập chung registry. Hãy mô tả các bước lưu image, nén, chuyển file, kiểm tra checksum và nạp image.
2. Vì sao cần truyền file checksum qua một kênh tin cậy? Điều gì xảy ra nếu archive và checksum cùng bị thay thế?
3. Một container có volume chứa dữ liệu nghiệp vụ. Vì sao docker image save không đủ để di chuyển toàn bộ ứng dụng sang máy khác?
4. Khi nào nên dùng docker export/import thay vì docker save/load? Những metadata nào có thể bị mất khi export/import?
5. Một image được lưu trên máy amd64 cần chạy trên máy arm64. Cần kiểm tra hoặc chuẩn bị những gì trước khi chuyển?
6. Vì sao image ID không phải cùng loại digest với manifest digest của registry?
7. Một image đã được phê duyệt có SBOM và chữ ký trong registry. Vì sao không nên giả định docker save tự mang theo mọi attestation liên quan?
8. Một archive có checksum đúng nhưng chứa private key trong layer cũ. Có thể xem image là an toàn không? Cần xử lý credential như thế nào?

## 17. Ghi nhớ

- Dùng **docker image save** để đóng gói image và các layer cần thiết; dùng **docker image load** để nạp archive vào image store.
- Archive hỗ trợ chuyển image qua mạng riêng, phương tiện offline hoặc môi trường không truy cập registry.
- Có thể nén archive bằng gzip, tính SHA-256 và đối chiếu checksum trước khi load.
- Checksum bảo vệ tính toàn vẹn của file so với giá trị tin cậy; chữ ký hoặc provenance mới hỗ trợ xác minh nguồn phát hành.
- **save/load** giữ image và metadata phù hợp cho việc phân phối; **export/import** làm việc với filesystem container và tạo image mới.
- Image archive không bao gồm writable layer, volume, network hoặc runtime state của container.
- Luôn kiểm tra tag, image ID, OS/architecture và yêu cầu triển khai ở máy đích.
- Bảo vệ archive như một artifact nội bộ vì layer có thể còn chứa dữ liệu nhạy cảm từng được đưa vào image.
