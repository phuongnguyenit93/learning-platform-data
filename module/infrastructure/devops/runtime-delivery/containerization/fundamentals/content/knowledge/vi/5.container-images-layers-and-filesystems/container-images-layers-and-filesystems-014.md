# Hạn chế của docker commit trong quy trình build có thể tái tạo

Trong chương **Cấu trúc image, layers và filesystem của container**, lệnh **docker commit** cho phép tạo một image mới từ trạng thái filesystem hiện tại của container. Cách này tiện khi cần lưu nhanh một môi trường đang thử nghiệm, nhưng có nhiều hạn chế nếu dùng làm quy trình build chính thức. Image được tạo ra có thể chạy được, song nhóm phát triển khó biết chính xác nó được tạo bằng những thao tác nào, phụ thuộc vào đầu vào nào và làm thế nào để tạo lại kết quả đó trong tương lai.

Đối với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, khả năng xây dựng, phân phối và chạy image phải đi cùng khả năng kiểm soát layers, runtime, bảo mật và vòng đời triển khai. Một image đáng tin cậy cần có nguồn gốc rõ ràng, quy trình tạo có thể xem xét, đầu vào được quản lý và kết quả có thể kiểm chứng. Dockerfile cùng build context được quản lý trong mã nguồn thường đáp ứng các yêu cầu này tốt hơn việc chụp lại trạng thái của một container bằng docker commit.

## 1. docker commit thực hiện điều gì?

Container được tạo từ image có một writable layer nằm phía trên các image layers chỉ đọc. Khi tiến trình cài package, tạo file hoặc chỉnh sửa cấu hình trong filesystem của container, các thay đổi đó thường được ghi vào writable layer.

Lệnh **docker commit** tạo một image mới từ những thay đổi trong writable layer của container. Image mới sử dụng image gốc làm nền và chứa thêm layer biểu diễn trạng thái đã thay đổi, cùng cấu hình image được lưu tại thời điểm commit. Cú pháp cơ bản:

~~~bash
docker commit CONTAINER IMAGE_NAME:TAG
~~~

Ví dụ, tạo container từ Ubuntu, cài một số công cụ rồi commit:

~~~bash
docker run -it --name tools-lab ubuntu:24.04 bash
~~~

Trong shell của container:

~~~bash
apt-get update
apt-get install -y curl ca-certificates
exit
~~~

Trở lại terminal host:

~~~bash
docker commit tools-lab local/tools-lab:manual
docker image ls
~~~

Image **local/tools-lab:manual** có thể được dùng để tạo container mới với filesystem đã ghi nhận các thay đổi nói trên:

~~~bash
docker run --rm local/tools-lab:manual curl --version
~~~

Lệnh commit thường tạm dừng container trong lúc tạo image để giảm nguy cơ filesystem thay đổi đồng thời. Có thể điều chỉnh hành vi này bằng tùy chọn của Docker, nhưng tắt cơ chế pause có thể làm snapshot không nhất quán nếu tiến trình đang ghi file. Việc pause container cũng không thay thế cơ chế backup nhất quán của database hoặc ứng dụng có trạng thái phức tạp.

Điểm quan trọng là commit ghi lại trạng thái filesystem của container tại một thời điểm. Nó không lưu lại đầy đủ lịch sử thao tác đã dẫn đến trạng thái đó.

## 2. Vì sao docker commit khó tạo ra build có thể tái tạo?

Một quy trình build có thể tái tạo cần xác định rõ đầu vào và các bước tạo image. Khi chạy lại quy trình với cùng đầu vào đã kiểm soát, nhóm phát triển có thể tạo ra kết quả tương đương hoặc, với build xác định, cùng nội dung image.

Docker commit bắt đầu từ kết quả cuối cùng của các thao tác thủ công. Những thao tác đó có thể không được ghi thành mã nguồn hoặc quy trình tự động. Vì vậy, người khác nhìn thấy image nhưng không biết chắc phải làm gì để tạo lại nó.

### 2.1. Không lưu lại các lệnh đã chạy và ý định của người tạo

Giả sử một kỹ sư mở shell trong container và thực hiện:

- Cập nhật package index.
- Cài một phiên bản thư viện cụ thể.
- Chỉnh sửa file cấu hình.
- Tạo user hệ thống.
- Sao chép một file nhị phân từ máy cá nhân.
- Thay đổi quyền của một thư mục.
- Xóa file tạm hoặc log.

Sau đó kỹ sư chạy docker commit. Image ghi nhận kết quả của các thay đổi trên filesystem, nhưng không có bản khai báo đầy đủ về thứ tự lệnh, lý do lựa chọn, phiên bản mong muốn hoặc nguồn tải file. Một người khác không thể tái hiện đáng tin cậy chỉ từ tên image.

Tên tag như **local/tools-lab:manual** cũng không chứng minh image được tạo theo một quy trình xác định. Tag là nhãn tham chiếu có thể được gán lại; nó không thay thế metadata nguồn gốc hoặc build recipe.

### 2.2. Phụ thuộc vào trạng thái không được khai báo

Container đang chạy có thể chứa những khác biệt không được ghi trong repository:

- File được tải thủ công từ Internet.
- Package được cài từ repository có trạng thái thay đổi theo thời gian.
- File cấu hình được sửa trực tiếp bằng editor.
- Biến môi trường hoặc tham số chạy được thiết lập riêng.
- File được tạo bởi một tiến trình trong lúc thử nghiệm.
- Thư viện hoặc công cụ được lấy từ máy của một thành viên.

Những yếu tố này làm cho hai lần commit từ hai container tưởng như giống nhau vẫn có thể tạo ra image khác nhau. Ngay cả khi filesystem cuối cùng có vẻ giống nhau, nhóm phát triển cũng khó xác minh những đầu vào đã dùng.

### 2.3. Không thể hiện rõ quan hệ giữa mã nguồn và image

Dockerfile thể hiện cách tạo image từ base image, package, mã nguồn và cấu hình. Nó có thể được review, version control, chạy trong CI và gắn với một commit của ứng dụng.

Image từ docker commit không tự chỉ ra:

- Repository và commit mã nguồn đã tạo ra nó.
- Phiên bản Dockerfile hoặc script build.
- Phiên bản package và dependency.
- Build arguments đã sử dụng.
- Base image chính xác theo digest.
- Người phê duyệt thay đổi và kết quả kiểm thử.
- Các bước tạo artifact hoặc migration đã chạy.

Có thể bổ sung nhãn, message hoặc thông tin bên ngoài khi commit, nhưng các metadata đó không tự khôi phục một build recipe đầy đủ.

### 2.4. Kết quả phụ thuộc thời điểm và môi trường

Nếu package repository thay đổi, cùng một thao tác cài đặt ở hai thời điểm có thể cài phiên bản khác nhau. Nếu file tải về ở một URL bị thay thế, nội dung nhận được cũng có thể khác. Nếu build trên hai kiến trúc CPU khác nhau, binary được tạo ra có thể khác nhau.

Docker commit chỉ ghi lại kết quả đã có trong container. Nó không kiểm soát những nguồn đầu vào này và không giúp xác định chúng có thay đổi hay không.

## 3. Hạn chế liên quan đến image layers và filesystem

Docker image được cấu thành từ các layer. Container có writable layer riêng; docker commit tạo image mới dựa trên các thay đổi filesystem của container. Cách tạo image này có một số hệ quả cần hiểu rõ.

### 3.1. Không thể hiện ý nghĩa của từng layer

Với Dockerfile, mỗi chỉ thị như FROM, RUN, COPY hoặc ADD mô tả một bước trong quá trình build. Lịch sử image có thể giúp liên hệ layer với các chỉ thị đó.

Với docker commit, layer mới chủ yếu phản ánh snapshot của thay đổi filesystem. Nó không mô tả có ý nghĩa rằng package nào được cài, cấu hình nào được sửa, file nào đến từ nguồn nào hoặc tại sao thay đổi đó cần thiết.

Có thể dùng:

~~~bash
docker history local/tools-lab:manual
~~~

để xem lịch sử các layer. Tuy nhiên, một layer commit không cung cấp lại toàn bộ các lệnh shell đã chạy trong container. Lịch sử image hữu ích cho việc quan sát nhưng không thay thế Dockerfile.

### 3.2. Xóa file không đồng nghĩa xóa dữ liệu khỏi layer nền

Giả sử một file bí mật được tạo trong một layer trước đó, sau đó bị xóa trong writable layer trước khi commit. Filesystem hợp nhất của image mới có thể không hiển thị file đó, nhưng dữ liệu trong layer cũ vẫn có thể tồn tại và có thể được truy xuất khi phân tích các layer.

Điều này cũng xảy ra với Dockerfile nếu bí mật được đưa vào một layer rồi mới xóa ở layer sau. Vì vậy, không đưa secret vào image trong bất kỳ bước build nào. Nếu secret đã bị đóng gói, cần xem nó là có khả năng bị lộ, thay secret và xây dựng lại image từ đầu với quy trình đúng.

### 3.3. Không bao gồm dữ liệu trong mounted volumes

Docker commit không đưa nội dung của mounted volumes vào image. Nếu container đang mount named volume hoặc bind mount, dữ liệu ở vị trí mount thuộc nguồn lưu trữ bên ngoài writable layer.

Ví dụ:

~~~bash
docker run -d --name db-lab -v pgdata:/var/lib/postgresql/data postgres:17
docker commit db-lab local/db-snapshot:manual
~~~

Image tạo từ lệnh commit không phải bản sao dữ liệu database trong volume **pgdata**. Nó không thể thay thế backup database hoặc snapshot storage có nhận thức về tính nhất quán của ứng dụng.

Đây là khác biệt quan trọng khi kiểm tra image: filesystem mà container nhìn thấy là kết quả hợp nhất của image, writable layer và các mount. Commit chỉ ghi nhận phần thay đổi phù hợp trong writable layer, không đóng gói tất cả dữ liệu đang nhìn thấy.

### 3.4. Writable layer không phải build context

Build context là tập hợp file được gửi tới builder khi thực hiện docker build. Dockerfile khai báo file nào cần sao chép hoặc sử dụng. Writable layer là nơi ghi thay đổi runtime của một container cụ thể.

Commit từ container không tái tạo được build context ban đầu. Nó cũng không tạo ra cấu trúc source tree, script cài đặt hoặc tài liệu cần thiết để một builder khác tạo lại image.

## 4. Hạn chế về kiểm thử, review và quản lý phiên bản

Image được tạo thủ công thường đi qua ít bước kiểm soát hơn một image được build từ mã nguồn trong CI.

### 4.1. Khó review thay đổi trước khi phát hành

Một Dockerfile có thể được đưa vào pull request. Reviewer xem được base image, lệnh cài package, file cấu hình, user runtime và entrypoint. Thay đổi có thể được thảo luận và phê duyệt trước khi build.

Với docker commit, reviewer thường chỉ nhận được image đã tạo. Họ có thể inspect filesystem, history và metadata, nhưng không có bản diff rõ ràng giữa ý định và quy trình tạo image. Việc đánh giá thay đổi bảo mật hoặc vận hành vì thế khó khăn hơn.

### 4.2. Khó chạy lại kiểm thử trong CI

CI cần một quy trình tự động có thể khởi chạy từ repository sạch. Nếu image phụ thuộc vào một container được kỹ sư tạo và sửa thủ công, CI không có bước chuẩn để tái tạo trạng thái đó.

Hệ quả thường gặp:

- Không thể build lại image khi cần vá lỗ hổng.
- Không thể kiểm thử thay đổi base image một cách có kiểm soát.
- Khó tạo image cho nhiều kiến trúc.
- Khó so sánh image giữa các nhánh mã nguồn.
- Khó chứng minh image production được tạo từ source đã review.

### 4.3. Tag có thể che giấu việc thay đổi artifact

Một tag có thể được trỏ tới image mới sau mỗi lần commit. Nếu tag **latest** hoặc một tag nội bộ được ghi đè, môi trường staging và production có thể không còn chạy cùng một image dù cấu hình triển khai trông giống nhau.

Nên dùng tag có ý nghĩa truy vết, ví dụ mã commit hoặc phiên bản phát hành, đồng thời ghi nhận digest bất biến của image đã triển khai. Digest cho biết nội dung artifact cụ thể mà runtime kéo về; tag chỉ là tên tham chiếu có thể thay đổi.

### 4.4. Khó tái dựng chuỗi cung ứng phần mềm

Một image production cần có thông tin nguồn gốc đủ để điều tra và vá lỗi: base image, dependency, phiên bản toolchain, source revision, build pipeline, kết quả scan và artifact digest. Docker commit không tự sinh ra chuỗi thông tin đó.

Các hệ thống build hiện đại có thể tạo provenance attestation và SBOM để ghi nhận thành phần phần mềm cùng thông tin về cách tạo artifact. Những thông tin này cần gắn với quy trình build được kiểm soát; không thể suy ra đầy đủ chỉ từ filesystem đã commit.

## 5. Rủi ro bảo mật khi dùng docker commit

Một container đang chạy có thể chứa nhiều dữ liệu không nên được đưa vào image. Vì commit chụp lại thay đổi filesystem, các file tạm và thông tin nhạy cảm có thể bị đóng gói ngoài ý muốn.

### 5.1. Secret và credential bị lưu trong image

Các ví dụ dễ gặp:

- File **.env** chứa database password.
- Token registry hoặc cloud credential.
- SSH private key được dùng để tải mã nguồn.
- File cấu hình chứa API key.
- History hoặc log ghi lại thông tin xác thực.
- File tạm chứa dữ liệu người dùng.

Nếu những file này tồn tại trong writable layer tại thời điểm commit, chúng có thể xuất hiện trong image. Chỉ xóa file ở một container sau đó không đảm bảo dữ liệu đã biến mất khỏi image cũ hoặc các layer được chia sẻ.

Cách xử lý đúng là không đưa secret vào build context hoặc image. Dùng BuildKit secret mounts trong bước build khi cần truy cập secret tạm thời; khi chạy ứng dụng, dùng secret manager hoặc cơ chế cấp secret của nền tảng.

### 5.2. Ghi lại dữ liệu cá nhân hoặc dữ liệu production

Container được dùng để điều tra sự cố có thể chứa log, dump database hoặc file do người dùng tải lên. Commit container đó có thể biến dữ liệu vận hành thành một artifact có thể được push lên registry và phân phối rộng hơn dự kiến.

Trước khi lưu hoặc chia sẻ image điều tra, phải xác định dữ liệu nào được phép đóng gói, ai được truy cập và thời gian lưu giữ. Với dữ liệu production, ưu tiên snapshot hoặc backup theo chính sách dữ liệu của hệ thống; không biến container đang chạy thành phương tiện sao chép dữ liệu tùy tiện.

### 5.3. Không thay thế kiểm soát quyền và cấu hình runtime

Commit có thể ghi lại một số thay đổi filesystem và cấu hình image được chỉ định bằng tùy chọn **--change**, nhưng nó không phải bản khai báo đầy đủ của môi trường chạy. Các cấu hình như port publishing, bind mount, network, resource limits, capabilities và một số tùy chọn bảo mật thuộc cấu hình khi tạo hoặc chạy container.

Không nên giả định image commit sẽ tự mang theo toàn bộ cấu hình triển khai của container nguồn. Hãy khai báo cấu hình runtime bằng Compose, manifest của nền tảng hoặc công cụ triển khai tương ứng.

## 6. So sánh docker commit với Dockerfile và docker build

| Tiêu chí | docker commit | Dockerfile và docker build |
|---|---|---|
| Cách tạo | Chụp thay đổi filesystem của container | Thực hiện các bước build đã khai báo |
| Tính tái tạo | Phụ thuộc trạng thái container và thao tác thủ công | Có thể tái tạo từ source, context và dependency được quản lý |
| Review | Khó biết đầy đủ thao tác đã làm | Có thể review diff Dockerfile và script |
| Tích hợp CI | Cần chuẩn bị container đã sửa | Dễ tự động hóa từ repository sạch |
| Truy vết | Không tự ghi recipe, source revision và dependency | Có thể liên kết build với commit, pipeline và provenance |
| Secret | Có nguy cơ ghi lại file nhạy cảm trong writable layer | Có thể loại khỏi context và dùng secret mount |
| Mounted volume | Không đóng gói nội dung volume | Chỉ đưa dữ liệu cần thiết vào build context hoặc artifact |
| Cấu hình runtime | Chỉ hỗ trợ một số thay đổi cấu hình image qua --change | Image config khai báo trong Dockerfile; runtime config khai báo riêng |
| Phù hợp | Snapshot tạm, điều tra và thử nghiệm | Image chuẩn cho phát triển, kiểm thử và phát hành |

Dockerfile không tự động bảo đảm build hoàn toàn xác định. Nếu Dockerfile dùng tag base image thay đổi, cài package không khóa phiên bản hoặc tải artifact không kiểm tra checksum, hai lần build vẫn có thể khác nhau. Lợi ích của Dockerfile là nó làm rõ các bước và tạo nơi để kiểm soát đầu vào.

## 7. Quy trình thay thế: chuyển thao tác thủ công thành Dockerfile

Khi một container thử nghiệm đã được cấu hình đúng, có thể dùng nó như nguồn thông tin để viết lại quy trình build có thể review.

### 7.1. Ghi nhận những thay đổi cần giữ

Có thể xem các file đã thay đổi trong writable layer bằng:

~~~bash
docker diff tools-lab
~~~

Kết quả thường có ký hiệu:

- **A:** file hoặc thư mục được thêm.
- **C:** file hoặc thư mục được thay đổi.
- **D:** file hoặc thư mục bị xóa.

**docker diff** giúp nhận diện thay đổi filesystem, nhưng không ghi lại đầy đủ lệnh, nguồn package hoặc ý định. Những file trong mounted volumes không được phản ánh như thay đổi thuộc writable layer.

Kiểm tra thêm cấu hình và lịch sử image:

~~~bash
docker inspect tools-lab
docker history local/tools-lab:manual
~~~

Sau đó ghi lại các thay đổi cần thiết thành các bước rõ ràng. Không sao chép mù quáng toàn bộ filesystem diff vào image mới; cần phân biệt file do ứng dụng tạo ra, cache, log, secret, dữ liệu tạm và file cấu hình thật sự cần thiết.

### 7.2. Viết Dockerfile

Thay vì lưu trạng thái container thủ công, có thể khai báo môi trường công cụ bằng Dockerfile:

~~~dockerfile
FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

CMD ["bash"]
~~~

Dockerfile này mô tả base image, các package cần cài, cách dọn package index và thư mục làm việc. Mỗi lần build, builder có thể thực hiện lại các chỉ thị trên.

Để kiểm soát chặt hơn, nên pin base image bằng digest thay vì chỉ dùng tag có thể thay đổi. Với package, cần khóa phiên bản hoặc sử dụng repository snapshot khi yêu cầu build có tính xác định cao. Với dependency của ứng dụng, sử dụng lockfile và kiểm tra checksum hoặc chữ ký của artifact khi có thể.

### 7.3. Build từ context đã quản lý

Đặt Dockerfile và các file cần thiết trong repository, sau đó build:

~~~bash
docker build -t example/tools:1.0.0 .
~~~

Có thể kiểm tra image:

~~~bash
docker image inspect example/tools:1.0.0
docker history example/tools:1.0.0
docker run --rm example/tools:1.0.0 bash --version
~~~

Build context nên được giới hạn bằng **.dockerignore**, để tránh gửi **.git**, cache, output build cũ, secret và file không cần thiết tới builder.

### 7.4. Tách bước build và bước chạy

Image nên chứa ứng dụng và các dependency cần thiết để chạy. Các cấu hình theo môi trường như URL database, credential, giới hạn tài nguyên và network nên được truyền khi chạy container hoặc qua hệ thống điều phối.

Ví dụ Dockerfile cho ứng dụng có thể khai báo user và entrypoint:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 build/libs/catalog-api.jar /app/app.jar

USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Ứng dụng được build ở một bước riêng, còn image runtime chỉ nhận artifact cần thiết. Với dự án Java, có thể dùng multi-stage build để biên dịch trong stage có JDK và chỉ sao chép JAR sang stage runtime có JRE. Nhờ vậy, compiler và các công cụ build không cần nằm trong image production.

## 8. Làm cho build có thể tái tạo tốt hơn

Muốn build có thể lặp lại và kiểm chứng, cần kiểm soát nhiều hơn Dockerfile.

### 8.1. Pin base image và dependency

Không dựa vào tag thay đổi như **latest** cho image phát hành. Có thể dùng tag phiên bản và digest:

~~~dockerfile
FROM ubuntu:24.04@sha256:REPLACE_WITH_VERIFIED_DIGEST
~~~

Digest trong ví dụ là placeholder; cần lấy digest thật từ registry đáng tin cậy trước khi sử dụng. Pin digest giúp xác định chính xác nội dung base image.

Dependency cũng cần được khóa. Ví dụ với Node.js, commit lockfile và dùng chế độ cài đặt tôn trọng lockfile. Với Java, quản lý phiên bản plugin, dependency và repository. Với Python, khóa phiên bản package và cân nhắc hash để xác minh artifact.

### 8.2. Kiểm soát nguồn tải và build arguments

Một URL tải file không đảm bảo nội dung bất biến. Khi tải binary hoặc archive trong build, hãy xác minh checksum hoặc chữ ký theo nguồn phát hành. Build argument nên được ghi nhận vì nó có thể làm thay đổi kết quả image.

Không truyền secret bằng ARG hoặc ENV nếu secret không được phép lưu trong image metadata hoặc layer. Dùng cơ chế secret mount của builder để cung cấp thông tin xác thực trong phạm vi bước cần dùng.

### 8.3. Làm rõ môi trường build

Ghi nhận phiên bản Docker Engine hoặc BuildKit, nền tảng build, kiến trúc đích và các biến đầu vào ảnh hưởng đến artifact. Nếu cần build đa kiến trúc, sử dụng cơ chế phù hợp như buildx và kiểm thử image trên từng nền tảng mục tiêu.

Không phải mọi build đều có thể tạo cùng digest nếu có timestamp, file sinh tự động hoặc dependency không xác định. Khi yêu cầu bit-for-bit reproducibility, cần xử lý cả những nguồn không xác định này, không chỉ viết Dockerfile.

### 8.4. Kiểm tra image trước khi phát hành

Một pipeline nên thực hiện các bước phù hợp với dự án:

1. Lấy source revision đã review.
2. Cài dependency từ lockfile hoặc nguồn đã pin.
3. Build image trong môi trường CI xác định.
4. Chạy unit test, integration test và smoke test.
5. Quét lỗ hổng image và kiểm tra secret bị đóng gói.
6. Tạo SBOM và provenance khi hệ thống hỗ trợ.
7. Gắn tag theo phiên bản hoặc source revision.
8. Push image lên registry.
9. Ghi nhận digest và dùng digest đó trong bước triển khai.

Quy trình này tạo được dấu vết từ source đến image và từ image đến môi trường chạy.

## 9. Khi nào docker commit vẫn hữu ích?

Docker commit không phải lệnh vô dụng. Nó có ích trong một số công việc có phạm vi hẹp:

**Điều tra sự cố.** Kỹ sư có thể chụp trạng thái filesystem của container để phân tích trong môi trường cách ly, khi cần giữ lại một trạng thái khó tái hiện ngay lập tức. Cần xử lý dữ liệu nhạy cảm và kiểm soát quyền truy cập vào image đó.

**Thử nghiệm nhanh.** Trong phòng lab, người học có thể cài thêm công cụ, thay đổi cấu hình và commit để tiếp tục một bài thực hành. Đây là cách thuận tiện để khám phá hành vi của container.

**Tạo snapshot tạm.** Trong một quy trình nội bộ có kiểm soát, commit có thể lưu tạm trạng thái filesystem trước khi thử nghiệm tiếp. Snapshot cần được gắn nhãn rõ là tạm thời và có chính sách xóa.

**Khôi phục thông tin để viết lại Dockerfile.** Một image commit có thể giúp giữ lại trạng thái cần kiểm tra trong lúc chuyển đổi từ thao tác thủ công sang quy trình khai báo.

Ngay cả trong những trường hợp này, nên ghi rõ ai tạo, thời điểm, container nguồn, mục đích và thời gian lưu. Không phát hành snapshot thủ công như image production chuẩn nếu chưa chuyển thành build recipe có thể review và chạy lại.

## 10. Những nhầm lẫn thường gặp

**Cho rằng commit lưu toàn bộ container đang nhìn thấy.** Nội dung mounted volume không được đóng gói vào image. Cần phân biệt writable layer với volume và bind mount.

**Cho rằng image commit có thể build lại chỉ bằng cách chạy commit lần nữa.** Commit cần container đã có trạng thái tương ứng. Nếu container mất hoặc trạng thái không còn, quy trình không thể tự tái tạo image.

**Cho rằng docker history là Dockerfile.** History cung cấp thông tin layer và chỉ thị được ghi nhận ở mức nhất định, nhưng không khôi phục đầy đủ script, context, source và đầu vào build.

**Cho rằng xóa secret trước commit là đủ nếu secret từng nằm trong layer trước đó.** Dữ liệu có thể còn trong layer cũ. Secret cần được giữ ngoài image ngay từ đầu; nếu đã lộ, phải thay credential và build lại.

**Cho rằng tag image là định danh bất biến.** Tag có thể được di chuyển sang image khác. Dùng digest để nhận diện artifact cụ thể.

**Cho rằng Dockerfile tự động làm build tái tạo được.** Dockerfile chỉ là một phần. Base image, package repository, dependency, file tải về, timestamp và kiến trúc cũng cần được kiểm soát.

**Cho rằng container đang chạy có thể commit mà không ảnh hưởng tính nhất quán.** Commit mặc định pause container trong lúc tạo image, nhưng snapshot filesystem vẫn không thay thế backup ứng dụng hoặc database có nhận thức về giao dịch.

## 11. Checklist quyết định và thay thế docker commit

Trước khi dùng image tạo từ commit trong một quy trình, hãy tự kiểm tra:

- [ ] Có biết chính xác container nguồn và image nền không?
- [ ] Có xác định được các file thay đổi bằng docker diff không?
- [ ] Có loại trừ secret, credential, log và dữ liệu người dùng không?
- [ ] Có xác định dữ liệu cần giữ nằm trong writable layer hay mounted volume không?
- [ ] Có thể mô tả lại các thay đổi thành Dockerfile hoặc script không?
- [ ] Base image và dependency có phiên bản hoặc digest được kiểm soát không?
- [ ] Có thể build từ repository sạch trong CI không?
- [ ] Có kiểm thử, scan và ghi nhận digest trước khi phát hành không?
- [ ] Có chính sách lưu và xóa snapshot tạm không?

Nếu câu trả lời cho các câu hỏi về nguồn gốc, dependency và build lại chưa rõ, hãy coi image commit là artifact điều tra hoặc thử nghiệm. Chuyển các thao tác cần giữ thành Dockerfile, script và cấu hình triển khai được quản lý trong repository.

## 12. Kết luận

Docker commit tạo image từ thay đổi filesystem của một container tại một thời điểm. Nó lưu kết quả, nhưng không mô tả đầy đủ quá trình đã tạo ra kết quả đó. Các thao tác thủ công, dependency không khóa, file nhạy cảm, mounted volumes và cấu hình runtime đều có thể khiến image khó tái tạo, khó review hoặc khó phát hành an toàn.

Dockerfile và quy trình build tự động giúp khai báo rõ base image, dependency, file đầu vào và các bước tạo image. Khi kết hợp version control, lockfile, digest, kiểm thử, scan và provenance, nhóm phát triển có thể tạo artifact có nguồn gốc và vòng đời rõ ràng. Docker commit vẫn hữu ích cho snapshot tạm và điều tra, còn image phát hành nên xuất phát từ quy trình build có thể kiểm soát và chạy lại.
