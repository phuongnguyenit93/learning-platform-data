# Tự đánh giá độ đúng, khả năng tái tạo build và chi phí vận hành

Sonatype Nexus Repository giúp tập trung lưu trữ, proxy và phân phối artifact trong chuỗi build. Tuy nhiên, việc pipeline tải được một dependency chưa đủ để kết luận hệ thống đang vận hành tốt. Nhóm cần biết artifact có đúng nguồn và đúng phiên bản hay không, một commit có tạo lại được cùng kết quả trên runner mới hay không, và chi phí lưu trữ, truyền dữ liệu, build cùng vận hành có nằm trong giới hạn chấp nhận được hay không.

Bài thực hành này xây dựng một phép đánh giá có thể lặp lại cho ba hệ sinh thái Maven, npm và Docker. Người học tạo một lượt chạy nền, kiểm tra luồng đọc và ghi qua Nexus, chạy lại trên môi trường sạch, so sánh dấu vân tay artifact, sau đó đo mức sử dụng tài nguyên và ước tính chi phí. Các phép thử dùng repository và runner dành riêng cho lab để không ảnh hưởng artifact hoặc pipeline production.

## Mục tiêu và sản phẩm bàn giao

Sau bài thực hành, người học có thể:

- Xác nhận dependency được lấy từ đúng hosted, proxy hoặc group repository trên Nexus.
- Phát hiện cấu hình cho phép ghi sai repository, ghi đè release hoặc dùng quyền rộng hơn nhu cầu.
- Tái tạo build từ commit cố định trên runner không có cache cục bộ và so sánh kết quả bằng checksum hoặc digest.
- Phân biệt cache của runner với cache proxy trên Nexus khi phân tích thời gian và lưu lượng.
- Ước tính chi phí theo dung lượng lưu trữ, truyền dữ liệu, thời gian compute, backup và công vận hành.
- Đề xuất thay đổi có số liệu hỗ trợ về quyền, retention, cache và quy mô hạ tầng.

Sản phẩm cuối cùng là một phiếu kết quả gồm cấu hình repository, bằng chứng request, kết quả kiểm tra tính toàn vẹn, kết quả build lặp lại, số liệu tài nguyên, phép tính chi phí và các hành động cần thực hiện.

## Bối cảnh và sơ đồ lab

Giả sử một nhóm phát triển dịch vụ nội bộ cần dùng thư viện Maven, package npm và image Docker. Nexus cung cấp các điểm đọc qua group repository và các điểm ghi riêng cho artifact do tổ chức phát hành.

```mermaid
flowchart LR
    CI[Runner CI sạch] --> MG[Maven group]
    CI --> NG[npm group]
    CI --> DG[Docker group]
    MG --> MH[Maven hosted]
    MG --> MP[Maven proxy]
    NG --> NH[npm hosted]
    NG --> NP[npm proxy]
    DG --> DH[Docker hosted]
    DG --> DP[Docker proxy]
    MP --> MU[Upstream Maven]
    NP --> NU[Upstream npm]
    DP --> DU[Upstream Docker]
    CI -->|Publish| MH
    CI -->|Publish| NH
    CI -->|Push image| DH
```

Tên repository và endpoint trong lab là giá trị minh họa. Thay bằng cấu hình của môi trường thử nghiệm đang sử dụng. Mô hình có thể chỉ triển khai một hoặc hai hệ sinh thái; ghi rõ phần không áp dụng trong phiếu kết quả.

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Maven group | `maven-public` | Điểm đọc dependency và plugin Maven |
| Maven hosted | `maven-releases` | Lưu release do tổ chức phát hành |
| Maven proxy | `maven-central` | Proxy Maven Central hoặc upstream đã duyệt |
| npm group | `npm-all` | Điểm đọc package nội bộ và package proxy |
| npm hosted | `npm-internal` | Lưu package do nhóm phát hành |
| npm proxy | `npmjs-proxy` | Proxy npm registry đã duyệt |
| Docker group | `docker-all` | Điểm pull image qua các thành viên group |
| Docker hosted | `docker-internal` | Lưu image nội bộ được build |
| Docker proxy | `docker-hub-proxy` | Proxy registry upstream đã duyệt |

## Chuẩn bị

### Quyền và môi trường

Chuẩn bị một project có pipeline build thực tế hoặc một project mẫu đại diện cho dịch vụ của nhóm. Chọn một commit cố định và ghi lại mã commit. Cần có quyền đọc repository group, quyền ghi vào hosted repository thử nghiệm và quyền xem log hoặc số liệu dung lượng Nexus. Nếu không có quyền quản trị Nexus, nhờ quản trị viên cung cấp số liệu blob store, request log và cấu hình cleanup cần thiết; không dùng tài khoản quản trị để chạy job CI.

Tạo một runner tạm thời hoặc runner có workspace và cache riêng. Với Docker, nên dùng daemon hoặc builder dùng một lần. Dùng tài khoản CI chỉ có quyền đọc trên group và quyền ghi tối thiểu trên hosted repository được giao. Đưa token vào secret store của CI. Không lưu token trong Git, không in biến môi trường ra log và không đưa thông tin xác thực vào phiếu bàn giao.

Chạy lab trên repository thử nghiệm hoặc namespace riêng. Không thử ghi đè release thật, không xóa cache proxy production, không chạy cleanup hay compact trên blob store production trong bài thực hành này. Nếu cần thử chính sách từ chối ghi đè, tạo một tọa độ hoặc tag dùng riêng cho lab.

### Ghi thông số đầu vào

Điền các endpoint và biến môi trường tương ứng. Các tên biến dưới đây chỉ là quy ước cho ví dụ lệnh:

```text
NEXUS_MAVEN_GROUP_URL=https://nexus.example.com/repository/maven-public/
NEXUS_MAVEN_HOSTED_URL=https://nexus.example.com/repository/maven-lab-releases/
NEXUS_NPM_GROUP_URL=https://nexus.example.com/repository/npm-all/
NEXUS_NPM_HOSTED_URL=https://nexus.example.com/repository/npm-lab/
NEXUS_DOCKER_GROUP=nexus.example.com:18443
NEXUS_DOCKER_HOSTED=nexus.example.com:18444
CI_COMMIT_SHA=<commit-co-dinh-cua-lab>
```

Đặt username, password và token trong secret store của CI, ví dụ `NEXUS_USERNAME`, `NEXUS_PASSWORD`, `NEXUS_NPM_TOKEN` và `NEXUS_DOCKER_PASSWORD`. Không điền giá trị bí mật vào tài liệu này. Ghi lại phiên bản Maven, npm, Node.js, Docker/BuildKit và image runner vì thay đổi toolchain có thể làm kết quả build khác nhau.

## Phần 1 — Lập đường cơ sở

Chạy pipeline hiện tại với cách cấu hình thông thường của nhóm. Chưa thay cache hoặc repository trong lượt này. Ghi lại:

- Commit, phiên bản công cụ, runner và trạng thái thành công/thất bại.
- Thời gian từ lúc job bắt đầu tới khi build và test hoàn tất.
- Thời gian cài dependency, thời gian build và thời gian publish nếu có.
- Dung lượng artifact đầu ra, checksum hoặc digest nếu pipeline đã tạo.
- Số liệu request và lưu lượng Nexus có thể truy xuất cho job.
- Trạng thái cache của Maven, npm, Docker và BuildKit.

Lượt chạy này là mốc so sánh hiệu năng của pipeline đang dùng. Nếu job thành công, điều đó chưa chứng minh dependency đã được tải qua Nexus: cache runner có thể đã chứa toàn bộ dependency hoặc image. Ghi rõ các cache hiện hữu để tránh xem lượt chạy nền là bằng chứng kiểm chứng nguồn.

## Phần 2 — Kiểm tra độ đúng của artifact và quyền repository

### Kiểm tra đường đọc và đường ghi

Đối chiếu cấu hình CI với sơ đồ repository đã thống nhất. Các bước resolve dependency cần dùng group repository; bước publish cần dùng hosted repository tương ứng. Kiểm tra cả cấu hình trong pipeline lẫn cấu hình mà công cụ thực sự nhận được.

Với Maven, dùng mirror trỏ tới group trong `settings.xml`. Ví dụ cấu hình tối giản:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-lab</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-lab</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

`id` trong `server` khớp với `id` của mirror. Với npm, kiểm tra `registry` và scope registry trong `.npmrc`; trường xác thực phải khớp hostname cùng path của endpoint. Với Docker, kiểm tra mọi lệnh `FROM`, `pull` và `push`: image nền cần được lấy qua Docker group, còn image do pipeline phát hành cần được đẩy tới Docker hosted. Đăng nhập Nexus ở một bước riêng không đảm bảo các lệnh sau tự động dùng endpoint đó.

Kiểm tra request log hoặc giao diện quản trị Nexus để xác nhận request từ runner đến đúng repository. Đối chiếu thời điểm, principal, đường dẫn artifact và trạng thái HTTP với log CI. Nếu proxy cache đã có artifact, Nexus vẫn phải ghi nhận request từ runner dù không có lượt tải mới từ upstream.

### Kiểm tra quyền tối thiểu và chính sách ghi

Dùng tài khoản CI dành cho lab để thực hiện các thao tác sau:

1. Đọc một dependency đã được phép qua group repository.
2. Thử publish một artifact thử nghiệm vào hosted repository được chỉ định.
3. Thử ghi vào group repository bằng một tọa độ hoặc tag thử nghiệm. Kết quả mong đợi là bị từ chối nếu group chỉ được thiết kế cho đọc.
4. Kiểm tra hành vi khi publish lại cùng release hoặc cùng tag thử nghiệm. Kết quả phải phù hợp với chính sách phát hành mà nhóm đã chọn.

Maven release thường nên được bảo vệ khỏi redeploy; snapshot có thể có quy tắc cập nhật riêng. Với npm và Docker, hành vi ghi đè phụ thuộc cấu hình repository và quy trình phát hành. Không mặc định mọi định dạng đều có cùng cơ chế bất biến. Nếu hệ thống không ngăn việc thay thế một tag, nhóm cần xác định biện pháp kiểm soát như quyền publish giới hạn, tag theo phiên bản, lưu digest và kiểm tra trước khi phát hành.

Ghi nhận thao tác nào được phép, thao tác nào bị từ chối và repository đã xử lý request. Nếu tài khoản CI có thể xóa, quản trị repository hoặc ghi vào kho không thuộc phạm vi job, đánh dấu là phát hiện cần thu hẹp quyền.

### Kiểm tra tính toàn vẹn

Chọn ít nhất một artifact đầu vào và một artifact đầu ra của mỗi hệ sinh thái được sử dụng. Lấy checksum từ nguồn phát hành đáng tin cậy hoặc từ manifest được pipeline tạo ra. Với file tải về, tính SHA-256 tại runner:

```bash
sha256sum path/to/artifact
```

So sánh kết quả với checksum đã được lưu độc lập. Với Maven, ghi tọa độ groupId/artifactId/version và checksum của file JAR hoặc POM. Với npm, kiểm tra `package-lock.json` và trường `integrity`, đồng thời ghi phiên bản package thực tế. Với Docker, ghi image reference cùng digest manifest; tag đơn thuần có thể được trỏ sang nội dung khác theo chính sách registry.

Không xem checksum do chính bước tải xuống vừa tính là bằng chứng độc lập về tính đúng. Checksum chỉ có ý nghĩa đối chiếu khi giá trị kỳ vọng đến từ nguồn tin cậy, chẳng hạn metadata phát hành đã xác minh, manifest được lưu cùng bản build đã ký hoặc digest đã được phê duyệt.

## Phần 3 — Đo khả năng tái tạo build

### Cố định đầu vào

Trước khi chạy lại, khóa các yếu tố có thể làm thay đổi kết quả:

- Dùng cùng commit và cùng cấu hình build; ghi lại biến build có ảnh hưởng tới nội dung artifact.
- Khai báo phiên bản dependency, plugin và toolchain rõ ràng. Maven cần kiểm tra cả plugin, parent POM và BOM; npm cần lockfile được commit; Dockerfile cần pin image nền bằng digest khi yêu cầu độ tái tạo cao.
- Dùng image runner và phiên bản công cụ cố định. Ghi lại kiến trúc CPU, hệ điều hành và phiên bản Docker/BuildKit nếu chúng ảnh hưởng output.
- Bảo đảm build không lấy dữ liệu động từ URL ngoài luồng dependency đã khai báo, chẳng hạn script cài binary không khóa phiên bản.

Nexus cung cấp một điểm phân phối artifact tập trung và cache proxy; bản thân Nexus không làm cho build trở nên tái lập. Kết quả còn phụ thuộc việc khóa dependency, toolchain, cấu hình build và các dữ liệu đầu vào khác.

### Chạy trên hai môi trường sạch

Tạo hai runner độc lập hoặc hai lượt chạy trên runner dùng một lần. Mỗi lượt cần workspace mới, local cache mới và không import cache Docker/BuildKit từ lần trước. Chỉ cho runner truy cập Nexus cùng các dịch vụ nội bộ thật sự cần cho pipeline; chặn đường tải dependency trực tiếp từ registry công cộng trong phạm vi môi trường lab. Nexus vẫn cần kết nối upstream của proxy nếu artifact chưa có trong proxy cache.

Với Maven, chỉ định local repository riêng cho mỗi lượt:

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"
MAVEN_REPO="${RUNNER_TEMP}/m2-${CI_JOB_ID}"
test ! -e "$MAVEN_REPO"
mvn -B -s ci/settings.xml \
  "-Dmaven.repo.local=${MAVEN_REPO}" clean verify
```

Với npm, dùng `npm ci` theo lockfile và cache mới:

```bash
set -eu
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"
NPM_CACHE="${RUNNER_TEMP}/npm-${CI_JOB_ID}"
test ! -e "$NPM_CACHE"
npm ci --cache "$NPM_CACHE" --prefer-online
```

Đảm bảo `.npmrc` hiệu lực của job trỏ tới npm group. Ví dụ cấu hình cho môi trường lab:

```ini
registry=https://nexus.example.com/repository/npm-all/
//nexus.example.com/repository/npm-all/:_authToken=${NEXUS_NPM_TOKEN}
```

Đường dẫn xác thực phải khớp hostname và path của registry. Nếu pipeline dùng pnpm, Yarn hoặc công cụ khác, giữ đúng package manager của dự án và cấp cache riêng cho nó; không đổi công cụ giữa hai lượt so sánh.

Với Docker, dùng daemon/builder mới, image nền tham chiếu qua Docker group và tắt cache layer cho lượt đánh giá:

```bash
docker build --pull --no-cache \
  -t "$NEXUS_DOCKER_HOSTED/team/service:${CI_COMMIT_SHA}" .
```

Lệnh trên minh họa việc tạo image mới; Dockerfile phải chỉ rõ registry Nexus trong `FROM`. Nếu pipeline dùng BuildKit cache từ xa, không import cache đó trong hai lượt kiểm tra. Khi cần xác minh publish, push image vào Docker hosted thử nghiệm và lưu digest trả về.

### So sánh kết quả

Với mỗi lượt, lưu log build, danh sách dependency, phiên bản công cụ, kích thước artifact và checksum SHA-256 hoặc digest OCI. So sánh đầu ra giữa hai lượt chạy cùng commit.

| Kết quả | Diễn giải | Hành động |
|---|---|---|
| Checksum/digest giống nhau | Đầu ra phù hợp với mức tái tạo đã kiểm tra | Lưu bằng chứng và cấu hình đầu vào |
| Checksum khác nhưng nội dung logic tương đương | Có thể có timestamp, metadata, thứ tự file hoặc thông tin build thay đổi | Kiểm tra cấu hình reproducible build và metadata trong artifact |
| Dependency hoặc phiên bản công cụ khác | Đầu vào chưa được khóa hoặc cấu hình runner khác nhau | Khóa version, lockfile, image runner và plugin |
| Lượt chạy sạch không tải được artifact | Group, proxy, quyền, upstream hoặc network policy có vấn đề | Đối chiếu log CI, request log Nexus và log proxy |
| Build thành công nhưng không có request Nexus | Cache ngoài dự kiến hoặc công cụ đang dùng endpoint khác | Kiểm tra cache, URL trong lockfile, mirror và mọi lệnh pull |

Không phải mọi định dạng artifact đều mặc định tạo ra byte giống hệt nhau. Nếu nhóm yêu cầu reproducible build ở mức byte, cần cấu hình công cụ build để loại bỏ timestamp và metadata biến thiên, đồng thời cố định môi trường. Nếu chỉ cần tái tạo chức năng, phải định nghĩa rõ phép kiểm tra tương đương, ví dụ cùng dependency graph, cùng test và cùng digest image nền; không đánh dấu đạt chỉ dựa trên việc pipeline kết thúc với mã 0.

### Phân biệt cache runner và cache Nexus

Sau hai lượt cache sạch ở runner, có thể chạy thêm một lượt với cùng commit để quan sát hiệu năng khi proxy cache đã ấm. Ghi riêng:

- Cache runner: Maven local repository, npm cache, Docker image/layer và BuildKit cache.
- Cache Nexus: artifact đã được proxy repository lưu trên máy chủ Nexus.
- Upstream: registry hoặc repository bên ngoài mà Nexus proxy truy cập khi cache miss.

Nếu runner sạch vẫn gửi request tới Nexus và build thành công, đó là bằng chứng luồng phân phối hoạt động. Nếu Nexus không tải lại từ upstream, có thể proxy cache đã phục vụ artifact. Không xóa cache proxy production để ép cache miss. Nếu cần kiểm tra hành vi cache miss, dùng proxy repository thử nghiệm và một artifact chưa được cache trong môi trường đó.

## Phần 4 — Đo chi phí vận hành

### Thu thập số liệu

Chọn một khoảng đo đủ dài để bao gồm nhiều pipeline và chu kỳ cleanup, chẳng hạn một tuần hoặc một chu kỳ phát hành. Với mỗi job, ghi thời gian build, thời gian chờ, số byte tải từ Nexus, số byte publish, số lần request, số lần retry và trạng thái thành công. Với Nexus, ghi dung lượng blob store đầu kỳ/cuối kỳ, mức tăng theo repository hoặc định dạng nếu giao diện quản trị cung cấp, lưu lượng mạng, CPU/RAM và thời gian gián đoạn.

Ghi riêng dữ liệu backup: dung lượng bản sao, số bản giữ lại, thời gian tạo và thời gian phục hồi thử nghiệm. Nếu backup lưu sang object storage hoặc vùng khác, ghi chi phí lưu trữ và truyền dữ liệu tương ứng. Ghi thời gian nhân sự dành cho xử lý lỗi, cấp quyền, dọn repository và bảo trì.

| Nhóm chi phí | Số liệu cần thu | Ví dụ nguồn đo |
|---|---|---|
| Lưu trữ | Dung lượng blob store, tăng trưởng theo ngày/tháng, dung lượng backup | Dashboard Nexus, hệ thống lưu trữ và backup |
| Truyền dữ liệu | Byte từ runner tới Nexus, byte từ Nexus tới upstream, byte publish | Network metrics, proxy logs, CI logs |
| Compute | CPU/RAM và thời gian phục vụ Nexus; phút runner cho mỗi build | Monitoring Nexus và CI |
| Vận hành | Giờ quản trị, xử lý incident, cập nhật và kiểm tra restore | Timesheet hoặc nhật ký vận hành |
| Độ tin cậy | Job thất bại do Nexus, thời gian gián đoạn, thời gian phục hồi | CI history và incident records |

Không cộng trùng lưu lượng cùng một request ở nhiều điểm đo. Ví dụ byte runner tải từ Nexus và byte Nexus tải từ upstream là hai chặng khác nhau; chúng có thể đều phát sinh chi phí nhưng phải gắn đúng đơn giá của từng chặng.

### Ước tính dung lượng và chi phí

Nếu có số liệu dung lượng blob store ở hai thời điểm, ước tính tăng trưởng tháng theo công thức:

\[
G_{month}=\frac{S_{end}-S_{start}}{D}\times 30
\]

Trong đó \(S_{start}\) và \(S_{end}\) là dung lượng cùng đơn vị, còn \(D\) là số ngày giữa hai lần đo. Đây là ước tính tuyến tính; cần kiểm tra lại khi có đợt phát hành lớn, retention thay đổi hoặc cleanup chạy theo lịch.

Ước tính chi phí tháng bằng các thành phần có đơn giá thực tế của tổ chức:

\[
C_{month}=S\times R_s+B_{out}\times R_{out}+B_{up}\times R_{up}+H_n\times R_n+H_r\times R_r+H_o\times R_o+C_{backup}
\]

Trong đó:

- \(S\): dung lượng lưu trữ trung bình trong tháng; \(R_s\): đơn giá lưu trữ trên mỗi GB-tháng.
- \(B_{out}\), \(B_{up}\): lượng dữ liệu truyền tới runner và từ Nexus tới upstream; \(R_{out}\), \(R_{up}\): đơn giá tương ứng.
- \(H_n\), \(H_r\): giờ compute được phân bổ cho Nexus và runner; \(R_n\), \(R_r\): đơn giá mỗi giờ tương ứng.
- \(H_o\): giờ công vận hành; \(R_o\): chi phí nhân sự quy đổi mỗi giờ.
- \(C_{backup}\): chi phí backup, bản sao và kiểm tra phục hồi.

Đơn giá có thể bằng 0 hoặc được tính gộp trong hạ tầng dùng chung. Ghi rõ giả định và đơn vị; không dùng một đơn giá lưu trữ để đại diện cho compute, egress và nhân sự. Khi so sánh hai cấu hình, dùng cùng khoảng thời gian, cùng số build thành công và cùng cách phân bổ chi phí.

Tính thêm chi phí trên mỗi build thành công:

\[
C_{build}=\frac{C_{month}}{N_{successful\ builds}}
\]

Nếu muốn so sánh chi phí theo nhóm dự án, phân bổ theo dung lượng, request, byte truyền hoặc số job tùy dữ liệu sẵn có. Nêu rõ phương pháp phân bổ để nhóm khác có thể diễn giải cùng kết quả.

### Đánh giá retention và cleanup

Phân loại artifact trước khi đặt chính sách lưu giữ:

- Release đã phát hành: lưu theo yêu cầu truy vết, rollback và tuân thủ của tổ chức.
- Snapshot và build thử: có thể có thời hạn ngắn hơn, nhưng cần giữ đủ cho nhánh đang hoạt động và điều tra sự cố.
- Proxy cache: dùng chính sách phù hợp với tần suất sử dụng, dung lượng và khả năng tải lại từ upstream.
- Docker image: xác định cách xử lý tag cũ, digest đang được triển khai và image phục vụ rollback.

Trong repository thử nghiệm, xem trước số lượng và dung lượng artifact sẽ bị cleanup theo chính sách dự kiến. Xác nhận các phiên bản đang được triển khai hoặc cần rollback không nằm trong tập bị xóa. Sau khi được phê duyệt, chạy cleanup trong môi trường lab và đo lại dung lượng. Một số blob store chỉ giải phóng dung lượng vật lý sau tác vụ compact tương ứng; kiểm tra trạng thái và hướng dẫn của phiên bản Nexus đang vận hành trước khi kết luận cleanup không hiệu quả.

Đừng xóa artifact chỉ để đạt một con số dung lượng. So sánh dung lượng tiết kiệm với chi phí tải lại, thời gian build, rủi ro mất khả năng rollback và yêu cầu lưu trữ. Với proxy, cache quá ngắn có thể làm tăng lượt tải upstream; cache quá dài có thể giữ nội dung ít dùng. Chọn retention theo dữ liệu sử dụng thực tế.

## Phiếu ghi kết quả

Điền một dòng cho mỗi lượt chạy. Có thể mở rộng bảng theo số job hoặc định dạng artifact:

| Lượt | Commit | Cache runner | Kết quả | Thời gian | Byte Nexus | SHA-256/digest | Ghi chú |
|---|---|---|---|---:|---:|---|---|
| A — baseline |  | Hiện trạng |  |  |  |  |  |
| B — clean 1 |  | Trống |  |  |  |  |  |
| C — clean 2 |  | Trống |  |  |  |  |  |
| D — warm |  | Có chủ đích |  |  |  |  |  |

Ghi thêm số liệu vận hành:

| Chỉ số | Giá trị | Đơn vị/khoảng đo | Nguồn |
|---|---:|---|---|
| Blob store đầu kỳ |  | GB |  |
| Blob store cuối kỳ |  | GB |  |
| Tăng trưởng ước tính |  | GB/tháng |  |
| Backup và retention |  | GB, ngày |  |
| Dữ liệu runner tải từ Nexus |  | GB |  |
| Dữ liệu Nexus lấy từ upstream |  | GB |  |
| Thời gian compute |  | giờ |  |
| Giờ công vận hành |  | giờ |  |
| Chi phí tháng ước tính |  | tiền tệ/tháng |  |
| Chi phí mỗi build thành công |  | tiền tệ/build |  |

## Tiêu chí đánh giá

Đánh dấu đạt khi có bằng chứng tương ứng. Nếu một định dạng không được dự án sử dụng, ghi “không áp dụng” và nêu lý do.

- [ ] Maven, npm và Docker (nếu áp dụng) resolve hoặc pull qua đúng group repository trên Nexus.
- [ ] Publish đi tới hosted repository được chỉ định; quyền ghi vào group hoặc repository ngoài phạm vi bị từ chối.
- [ ] Chính sách release, snapshot và tag được kiểm tra bằng artifact thử nghiệm; hành vi ghi đè phù hợp quy định nhóm.
- [ ] Checksum hoặc digest được đối chiếu với giá trị kỳ vọng từ nguồn đáng tin cậy.
- [ ] Hai lượt build từ runner sạch dùng cùng commit, lockfile, toolchain và cấu hình đầu vào đã ghi lại.
- [ ] Kết quả hai lượt được so sánh bằng checksum/digest hoặc phép kiểm tra tương đương đã định nghĩa trước.
- [ ] Request log Nexus chứng minh runner đã sử dụng Nexus; không nhầm cache runner với cache proxy.
- [ ] Có số liệu lưu trữ, truyền dữ liệu, compute, backup và giờ công trong khoảng đo xác định.
- [ ] Công thức chi phí nêu rõ đơn vị, đơn giá và cách phân bổ; chi phí mỗi build thành công được tính khi có dữ liệu.
- [ ] Retention và cleanup được xem xét trong môi trường thử nghiệm, có kiểm tra tác động tới rollback.

Một đánh giá tốt phải ghi cả giới hạn đo. Ví dụ: thiếu log theo repository thì không thể phân bổ chính xác dung lượng; chỉ có một lượt build thì chưa thể kết luận độ tái tạo; không có checksum kỳ vọng độc lập thì chưa thể khẳng định artifact đúng nguồn. Ghi rõ dữ liệu còn thiếu và người hoặc hệ thống cần cung cấp dữ liệu đó.

## Kết luận và hành động sau lab

Từ phiếu kết quả, phân loại phát hiện theo mức ảnh hưởng và đề xuất hành động có thể đo lại. Ví dụ: sửa mirror hoặc registry URL nếu request đi sai đường; thu hẹp quyền nếu CI có thể ghi vào repository không cần thiết; khóa dependency và image digest nếu hai lượt build dùng đầu vào khác nhau; điều chỉnh retention nếu dung lượng tăng nhanh hơn dự báo; hoặc cải thiện backup nếu thời gian phục hồi vượt mục tiêu của nhóm.

Mỗi hành động nên có người phụ trách, thời hạn, chỉ số trước/sau và một lượt kiểm tra lại trên runner sạch. Sau khi thay đổi, chạy lại cùng commit hoặc cùng bộ dữ liệu kiểm thử để so sánh. Lưu log CI, request log Nexus, checksum/digest, số liệu blob store và bảng chi phí cùng mã lần chạy để kết quả có thể được kiểm tra độc lập.

## Dọn dẹp môi trường lab

Sau khi lưu bằng chứng, xóa các package, image, tag và tài khoản thử nghiệm theo quy trình quản trị của môi trường lab. Thu hồi token tạm thời, dừng runner dùng một lần và xác nhận repository thử nghiệm không còn dữ liệu cần giữ. Không xóa log hoặc manifest đang được dùng làm bằng chứng. Nếu lab sử dụng blob store hoặc repository dùng chung, chỉ quản trị viên được ủy quyền mới thực hiện cleanup theo chính sách đã duyệt.
