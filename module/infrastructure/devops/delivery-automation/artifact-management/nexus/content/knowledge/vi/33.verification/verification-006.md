# Kiểm tra pipeline dùng Nexus từ môi trường không có cache cục bộ

Một pipeline có thể chạy thành công trên máy phát triển hoặc runner đã dùng lâu ngày dù cấu hình Nexus bị sai. Maven có thể lấy thư viện từ thư mục `.m2`, npm có thể dùng gói trong cache, còn Docker có thể dùng image và layer đã tải từ trước. Khi chuyển sang runner mới, các phụ thuộc này biến mất và lỗi định tuyến, xác thực hoặc cấu hình repository mới xuất hiện.

Bài kiểm tra này xác nhận một pipeline có thể khôi phục phụ thuộc từ Sonatype Nexus Repository khi môi trường build bắt đầu với cache cục bộ trống. Phạm vi gồm Maven, npm và Docker; cùng một nguyên tắc áp dụng cho công cụ build khác: tạo vùng cache mới, buộc công cụ sử dụng endpoint Nexus đã cấu hình, chạy tác vụ thực tế và đối chiếu dấu vết truy cập ở cả phía CI lẫn Nexus.

## Kết quả cần chứng minh

Sau khi hoàn tất, nhóm vận hành cần có bằng chứng rằng:

- Runner không dùng lại cache phụ thuộc hoặc image từ lần chạy trước.
- Maven, npm và Docker lấy nội dung qua đúng repository hoặc repository group trên Nexus.
- Tài khoản CI có quyền đọc cần thiết; thao tác phát hành artifact dùng repository hosted phù hợp.
- Pipeline vẫn hoàn thành khi runner không được truy cập trực tiếp các registry công cộng.
- Phiên bản và checksum của artifact đầu vào, đầu ra có thể đối chiếu để phát hiện sai lệch.

Điều kiện “không có cache cục bộ” nói về máy chạy pipeline. Cache của proxy repository trên Nexus vẫn có thể tồn tại và được dùng bình thường. Khi proxy đã lưu một artifact, Nexus có thể trả nội dung đó mà không cần tải lại từ upstream. Vì vậy, log không có lượt tải upstream trong lần chạy thứ hai không chứng minh pipeline đã bỏ qua Nexus.

## Mô hình kiểm tra

```mermaid
flowchart LR
    CI[Runner mới, cache trống] -->|Maven / npm / Docker pull| GROUP[Repository group trên Nexus]
    GROUP -->|Đã có trong hosted hoặc proxy cache| ART[Artifact được trả về]
    GROUP -->|Chưa có trong proxy cache| PROXY[Proxy repository]
    PROXY --> UP[Registry upstream]
    UP --> PROXY
    PROXY --> GROUP
    ART --> BUILD[Build và kiểm thử]
    BUILD -->|Publish nếu có| HOSTED[Hosted repository trên Nexus]
```

Repository group là điểm truy cập đọc thống nhất cho CI. Group thường tập hợp các hosted repository nội bộ và proxy repository tương ứng, chẳng hạn Maven group gồm kho release nội bộ cùng proxy Maven Central. npm group có thể kết hợp kho package nội bộ và npm proxy. Docker group có thể cung cấp một endpoint để pull image từ các thành viên đã cấu hình.

Đường ghi cần được xác định riêng. Pipeline tải dependency qua group, nhưng khi publish package hoặc image phải đẩy tới hosted repository có quyền ghi. Không cấu hình bước deploy đẩy artifact vào group chỉ vì group là URL được dùng để đọc.

## Chuẩn bị runner và Nexus

### Runner sạch

Ưu tiên dùng runner tạm thời hoặc máy build mới cho mỗi lần kiểm tra. Nếu không thể tạo runner mới, cấp một đường dẫn cache duy nhất theo mã job cho từng công cụ. Đường dẫn phải chưa tồn tại trước khi bắt đầu. Không xóa cache dùng chung của runner đang phục vụ job khác; việc đó có thể làm gián đoạn pipeline và khiến kết quả kiểm tra khó tái lập.

Kiểm tra các vùng lưu trữ có thể làm kết quả sai lệch:

- Maven: local repository mặc định thường nằm trong `~/.m2/repository`; cả dependency lẫn plugin có thể đã được lưu ở đây.
- npm: cache thường nằm trong thư mục người dùng; `node_modules` trong workspace cũng có thể làm bước cài đặt không phản ánh việc tải mới.
- Docker: image, layer và cache của builder có thể tồn tại trong daemon hoặc BuildKit. Xóa workspace không làm sạch các vùng này.
- Wrapper và công cụ build: Maven Wrapper hoặc Gradle Wrapper có thể tải chính bản phân phối của công cụ từ URL riêng, độc lập với cấu hình repository dependency.

Với Docker, dùng daemon hoặc builder dùng một lần là cách kiểm tra rõ ràng nhất. Nếu phải dùng daemon dùng chung, tạo builder riêng và không chạy lệnh prune diện rộng trên máy đang phục vụ job khác.

### Repository và quyền truy cập

Trước khi chạy pipeline, xác nhận Nexus có các repository cần thiết và group đã đưa đúng thành viên vào cấu hình:

| Hệ sinh thái | Endpoint đọc trong ví dụ | Endpoint ghi khi phát hành |
|---|---|---|
| Maven | `https://nexus.example.com/repository/maven-public/` | Hosted release hoặc snapshot theo chính sách dự án |
| npm | `https://nexus.example.com/repository/npm-group/` | npm hosted nếu pipeline publish package |
| Docker | `nexus.example.com:18443` trỏ tới Docker group | Connector riêng trỏ tới Docker hosted |

Các tên trên là ví dụ. Thay bằng URL, tên repository và cổng Docker thực tế của tổ chức. Docker group và Docker hosted có thể dùng các cổng hoặc hostname khác nhau; cần cấu hình riêng endpoint pull và push nếu Nexus triển khai như vậy.

Tài khoản CI chỉ cần quyền đọc trên các repository dùng để resolve dependency và quyền ghi trên hosted repository mà job được phép phát hành. Cấp thông tin xác thực qua secret store của CI, không commit mật khẩu hoặc token vào source code, file cấu hình mẫu hay log build. Runner cũng cần tin cậy chứng thư TLS của Nexus; không tắt xác minh TLS để làm cho bài kiểm tra qua được.

Để chứng minh pipeline không âm thầm truy cập registry bên ngoài, cấu hình network policy của runner chỉ cho phép các đích cần thiết như hệ thống quản lý mã nguồn, dịch vụ CI và Nexus. Nexus vẫn cần quyền kết nối tới upstream tương ứng để proxy lấy artifact khi cache miss. Phân biệt rõ egress của runner với egress của máy chủ Nexus.

## Kiểm tra Maven

### Ép Maven đi qua repository group

Trong `settings.xml` dành cho CI, khai báo mirror trỏ tới Maven group. `mirrorOf` đặt thành `*` để Maven chuyển các yêu cầu repository dependency và plugin qua mirror này, kể cả khi project khai báo repository khác.

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

`id` trong phần `server` phải khớp với `id` của mirror để Maven gắn thông tin xác thực vào yêu cầu tương ứng. Nếu Nexus cho phép đọc ẩn danh, có thể bỏ phần credentials. Đường dẫn settings và biến môi trường phải được cấp trong job; không đưa giá trị bí mật vào file được lưu trong repository mã nguồn.

Maven Wrapper có thể tải Maven distribution theo `distributionUrl` trước khi Maven đọc `settings.xml`. Nếu runner không có sẵn Maven, hãy đặt URL distribution về nguồn nội bộ được tổ chức quản lý hoặc cài công cụ trong image runner. Mirror Maven không tự động chuyển hướng yêu cầu tải Maven Wrapper distribution.

### Dùng local repository mới

Ví dụ dưới đây tạo một local repository theo từng job. `RUNNER_TEMP` và `CI_JOB_ID` là biến minh họa; ánh xạ chúng sang biến tương ứng của hệ thống CI đang dùng.

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

MAVEN_REPO="${RUNNER_TEMP}/m2-nexus-${CI_JOB_ID}"
test ! -e "$MAVEN_REPO"

mvn -B \
  -s ci/settings.xml \
  "-Dmaven.repo.local=${MAVEN_REPO}" \
  clean verify
```

Lệnh chỉ thành công khi Maven tải được dependency và plugin cần thiết vào local repository mới, rồi hoàn tất vòng build và kiểm thử. Nếu dự án dùng profile, toolchain hoặc tham số build riêng trong CI thật, hãy giữ nguyên các tham số đó để bài kiểm tra phản ánh pipeline thực tế.

### Xác minh kết quả Maven

Kiểm tra log build cho thấy Maven dùng mirror Nexus và các URL artifact thuộc endpoint đã khai báo. Đối chiếu access/request log của Nexus theo thời gian chạy, địa chỉ runner, tài khoản CI và đường dẫn artifact. Nếu dependency được phục vụ từ proxy cache, lượt truy cập của runner vẫn phải xuất hiện ở Nexus dù proxy không tải lại từ upstream.

Kiểm tra cả plugin Maven, parent POM, BOM và dependency được khai báo trong profile. Một build có thể tải dependency chính qua Nexus nhưng vẫn thất bại khi plugin hoặc parent POM bị cấu hình ở một repository khác. Mirror `*` giúp bao phủ các repository Maven, còn việc tải Maven Wrapper distribution vẫn cần kiểm tra riêng.

## Kiểm tra npm

### Trỏ registry và cache về vùng riêng

Tạo cấu hình npm của CI trỏ tới npm group. Có thể lưu cấu hình không chứa bí mật trong repository, sau đó truyền token qua biến môi trường của CI:

```ini
registry=https://nexus.example.com/repository/npm-group/
//nexus.example.com/repository/npm-group/:_authToken=${NEXUS_NPM_TOKEN}
```

Đảm bảo đường dẫn xác thực khớp chính xác hostname và path của registry. Nếu tổ chức dùng registry riêng cho một scope như `@team`, khai báo scope đó trỏ tới endpoint nội bộ tương ứng và xác nhận endpoint là hosted hoặc group theo mục đích sử dụng.

Chạy cài đặt với cache mới:

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

NPM_CACHE="${RUNNER_TEMP}/npm-nexus-${CI_JOB_ID}"
test ! -e "$NPM_CACHE"

export npm_config_registry="https://nexus.example.com/repository/npm-group/"
npm ci --cache "$NPM_CACHE" --prefer-online
```

`npm ci` cài đúng tập package theo lockfile và làm mới `node_modules`, phù hợp với pipeline có `package-lock.json`. Nếu dự án dùng package manager hoặc lockfile khác, chạy đúng lệnh cài đặt của pipeline đó với cache riêng tương ứng. Không thay lệnh build thật bằng một lệnh cài đặt đơn giản rồi kết luận toàn bộ pipeline đã được kiểm tra.

### Xác minh kết quả npm

Trước khi cài đặt, có thể ghi lại cấu hình registry hiệu lực bằng `npm config get registry`. Sau khi chạy, đối chiếu request log Nexus để xác nhận runner đã gọi npm group. Kiểm tra lockfile, đặc biệt các trường `resolved`, để phát hiện URL registry bên ngoài được ghi cố định. Nếu lockfile chứa URL ngoài dự kiến, hãy xác định hành vi của phiên bản npm đang dùng và chuẩn hóa lockfile theo quy trình của dự án; không dựa riêng vào giá trị `registry` để kết luận mọi package đều được tải từ Nexus.

Nếu cài đặt thành công khi runner bị chặn truy cập trực tiếp registry công cộng và log Nexus ghi nhận các yêu cầu package tương ứng, đó là bằng chứng mạnh cho thấy dependency được phân phối qua Nexus. Lưu ý npm lifecycle script có thể tải thêm tài nguyên từ URL riêng; kiểm tra network log nếu pipeline có script như vậy.

## Kiểm tra Docker

### Tách endpoint pull và push

Docker thường dùng connector port hoặc hostname để truy cập repository. Trong ví dụ, `DOCKER_PULL_REGISTRY` trỏ tới Docker group, còn `DOCKER_PUSH_REGISTRY` trỏ tới Docker hosted. Thay các giá trị bằng endpoint đã được quản trị Nexus công bố.

Dockerfile cũng phải tham chiếu image nền qua Docker group, ví dụ:

```dockerfile
FROM nexus.example.com:18443/library/alpine:3.20
```

Nếu Dockerfile vẫn dùng `FROM alpine:3.20`, daemon có thể tải image trực tiếp từ Docker Hub tùy cấu hình. Việc chỉ đăng nhập Nexus ở bước cuối không chứng minh image nền đã đi qua Nexus.

### Pull và build trên daemon sạch

Trên runner có daemon hoặc builder dùng một lần, đặt vùng cấu hình Docker riêng và đăng nhập bằng secret:

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

export DOCKER_CONFIG="${RUNNER_TEMP}/docker-config-${CI_JOB_ID}"
mkdir -p "$DOCKER_CONFIG"

printf '%s' "$NEXUS_DOCKER_PASSWORD" | \
  docker login "$DOCKER_PULL_REGISTRY" \
    --username "$NEXUS_DOCKER_USERNAME" --password-stdin

docker pull "$DOCKER_PULL_REGISTRY/library/alpine:3.20"
docker build --pull --no-cache \
  -t "$DOCKER_PUSH_REGISTRY/team/app:${CI_COMMIT_SHA}" .
docker push "$DOCKER_PUSH_REGISTRY/team/app:${CI_COMMIT_SHA}"
```

Nếu endpoint push dùng hostname hoặc cổng khác endpoint pull, đăng nhập endpoint hosted riêng trước lệnh push. `--pull` yêu cầu Docker kiểm tra image nền mới nhất theo tag; `--no-cache` bỏ qua cache layer của build. Cả hai tùy chọn đều hữu ích, nhưng daemon và builder sạch vẫn là điều kiện tốt nhất để chứng minh không có dữ liệu cũ che khuất lỗi. Nếu pipeline cấu hình BuildKit cache từ xa hoặc cache import/export, tắt cấu hình đó trong lượt kiểm tra hoặc ghi rõ ảnh hưởng của nó.

Không dùng repository group làm đích push. Kiểm tra image đã publish xuất hiện trong Docker hosted repository và có tag hoặc digest đúng với kết quả build. Nếu dự án không publish image ở pipeline đang kiểm tra, bỏ bước push và chỉ xác minh luồng pull cùng build.

### Xác minh kết quả Docker

Đối chiếu log Nexus với các request manifest và blob của image. Kiểm tra image nền có hostname Nexus trong tham chiếu, không chỉ kiểm tra lệnh `docker login`. Khi push, xác nhận request đi tới Docker hosted và image có thể được pull lại qua endpoint đọc dự kiến. Một image đã có sẵn trong daemon cũ không phải bằng chứng hợp lệ cho lượt kiểm tra cache trống.

## Chạy kiểm tra trong điều kiện mạng có kiểm soát

Sau khi cấu hình endpoint, chạy pipeline trên runner mới với quyền truy cập mạng giới hạn. Runner cần truy cập Nexus và các dịch vụ nội bộ thật sự cần cho job. Chặn truy cập trực tiếp tới Maven Central, npm registry, Docker Hub hoặc registry công cộng khác theo chính sách mạng của môi trường kiểm tra. Nexus được phép kết nối tới upstream đã cấu hình trong proxy repository.

Một lượt kiểm tra đạt yêu cầu khi pipeline hoàn thành từ cache cục bộ trống, log của công cụ chỉ ra endpoint Nexus theo cấu hình, và log phía Nexus ghi nhận yêu cầu từ runner. Nếu job có bước publish, xác nhận artifact được ghi vào hosted repository tương ứng. Nên giữ lại các bằng chứng sau cùng mã job và thời điểm chạy:

| Bằng chứng | Nội dung cần lưu | Điều cần xác nhận |
|---|---|---|
| Cấu hình CI | URL repository, tên cache riêng, phiên bản công cụ; che thông tin bí mật | Job dùng đúng endpoint và vùng cache mới |
| Log Maven/npm/Docker | Lệnh thực thi, kết quả và URL đã che token | Công cụ resolve hoặc pull qua Nexus; build kết thúc thành công |
| Log Nexus | Thời gian, repository, principal, đường dẫn và trạng thái request | Nexus nhận request từ runner và trả artifact cần thiết |
| Network policy/log | Quy tắc egress và kết quả kết nối | Runner không lấy dependency trực tiếp từ registry công cộng |
| Artifact đầu ra | Tọa độ package, tag/digest, checksum nếu có | Nội dung publish nằm trong hosted repository dự kiến |

Nếu cần chứng minh proxy thực sự lấy một artifact từ upstream, dùng một artifact hoặc phiên bản chưa được proxy lưu trong repository kiểm thử riêng. Quan sát request từ Nexus tới upstream và kết quả cache. Không xóa hoặc làm mất cache của proxy production chỉ để tạo cache miss; thao tác đó có thể ảnh hưởng các pipeline khác. Với bài kiểm tra định tuyến của runner, cache hit trên Nexus vẫn là kết quả hợp lệ.

## Đọc lỗi và khoanh vùng

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Maven báo thiếu artifact hoặc plugin | Mirror chưa áp dụng, group thiếu member, sai đường dẫn hoặc artifact chưa có ở upstream | Kiểm tra `settings.xml`, `mirrorOf`, repository group và log request Nexus; kiểm tra riêng URL tải Maven Wrapper |
| Maven trả `401` hoặc `403` | Credentials thiếu, server id không khớp mirror id hoặc principal thiếu quyền đọc | Kiểm tra secret mapping, `id` trong settings và quyền trên repository; không in token ra log |
| npm trả `E401` hoặc `E403` | Token sai/hết hạn, cấu hình auth không khớp path registry hoặc tài khoản thiếu quyền | Kiểm tra `.npmrc` hiệu lực, token và quyền đọc npm group/hosted |
| npm vẫn gọi registry công cộng | Lockfile có URL cố định, scope registry chưa cấu hình hoặc script cài đặt gọi URL riêng | Kiểm tra trường `resolved`, cấu hình scope và network log của lifecycle script |
| Docker pull bị `unauthorized` hoặc `manifest unknown` | Đăng nhập sai endpoint, thiếu quyền, sai tên image/tag hoặc group không chứa proxy cần thiết | Kiểm tra connector port, quyền, đường dẫn image, thành viên group và request log |
| Docker build thành công dù Nexus không có request | Image hoặc layer đã nằm trong daemon/builder cache, hoặc Dockerfile dùng registry khác | Chạy trên daemon/builder mới; kiểm tra mọi lệnh `FROM`, cache import và endpoint pull |
| Runner timeout hoặc lỗi TLS | DNS, firewall, proxy mạng hoặc CA của Nexus chưa được cài trong runner | Kiểm tra phân giải tên, đường đi mạng, chứng thư và thời gian hệ thống; giữ xác minh TLS bật |
| Nexus trả `404` cho package vừa publish | Publish nhầm hosted repository, group chưa chứa hosted đó hoặc proxy đã cache kết quả không tìm thấy | Kiểm tra repository đích, group membership và negative cache của proxy theo chính sách vận hành |

Không kết luận lỗi chỉ từ mã HTTP. Đối chiếu cùng một yêu cầu trong log công cụ, access/request log của Nexus và log mạng để xác định điểm phát sinh. `401/403` thường liên quan xác thực hoặc phân quyền; `404` có thể do tọa độ, tag, thành viên group hoặc cache kết quả không tìm thấy; `5xx` và timeout cần kiểm tra trạng thái Nexus, proxy upstream và mạng.

## Tiêu chí hoàn tất

Đánh dấu lượt kiểm tra là đạt khi tất cả điều kiện áp dụng đều được xác nhận:

- [ ] Runner hoặc vùng cache riêng bắt đầu ở trạng thái trống; không có cache cũ được dùng lại.
- [ ] Maven dùng mirror Nexus và hoàn tất build, bao gồm dependency, parent POM và plugin.
- [ ] npm dùng npm group, cài đặt theo lockfile và không tải package ngoài dự kiến.
- [ ] Docker pull image nền qua Docker group trên daemon/builder sạch; push, nếu có, đi tới Docker hosted.
- [ ] Log Nexus khớp thời gian, principal, repository và artifact của lượt chạy.
- [ ] Runner không cần truy cập trực tiếp registry công cộng để hoàn thành các bước dependency đã kiểm tra.
- [ ] Artifact đầu ra và checksum hoặc digest được đối chiếu khi pipeline có publish.
- [ ] Bằng chứng được lưu cùng mã job; log và cấu hình đã loại bỏ token, mật khẩu và dữ liệu bí mật.

Ghi kết quả gồm commit được kiểm tra, mã job, phiên bản Maven/npm/Docker, URL repository, loại runner, trạng thái từng hệ sinh thái và liên kết tới log Nexus. Nếu một hệ sinh thái không được pipeline sử dụng, ghi rõ “không áp dụng” thay vì đánh dấu đạt. Khi kiểm tra thất bại, lưu nguyên nhân cùng request ID hoặc dấu thời gian để người vận hành truy vết, sau đó chạy lại trên môi trường sạch sau khi sửa cấu hình.

Một lượt chạy thành công theo các điều kiện trên xác nhận pipeline có thể lấy artifact qua Nexus mà không phụ thuộc cache cục bộ của runner. Việc đó giúp phát hiện sớm cấu hình repository sai, giảm khác biệt giữa máy phát triển và CI, đồng thời tạo bằng chứng vận hành cho chuỗi build và phát hành artifact.
