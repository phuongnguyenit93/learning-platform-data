# Kiểm thử tải với giới hạn và dữ liệu gần thực tế

> **Chương:** Hiệu năng. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong chuỗi build và phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, backup và xử lý sự cố.

## 1. Bài toán: một con số RPS không mô tả được tải thật

Một Nexus phục vụ hàng trăm pipeline. Khi nhóm platform chạy thử bằng cách GET lặp một file nhỏ, hệ thống đạt 2.000 request/giây. Nhưng trong giờ phát hành, Maven restore chậm, Docker pull timeout, npm metadata request tăng vọt và publisher upload artifact lớn bị nghẽn. Benchmark trước đó không dự đoán được hiện tượng này vì chỉ đo một endpoint, một kích thước file và cache đã nóng.

Hiệu năng repository manager phụ thuộc vào hỗn hợp thao tác:

- Client đọc metadata, kiểm tra version và tải asset.
- CI tải dependency qua group/proxy, với cache hit và cache miss.
- Developer và pipeline pull Docker layer; nhiều layer được dùng chung.
- Publisher upload package, image layer hoặc archive có kích thước khác nhau.
- Task nền chạy cleanup, rebuild index, compact hoặc backup.
- Database, blob store, network và reverse proxy chịu tải đồng thời.

Một bài kiểm thử hữu ích phải tái hiện các đặc điểm này trong giới hạn an toàn, rồi đo latency, throughput, tỷ lệ lỗi và tài nguyên ở từng lớp.

Sau bài này, người học có thể:

1. Xây dựng workload profile gần với cách developer và CI dùng Nexus.
2. Chuẩn bị dataset có phân bố kích thước, số component và độ nóng cache phù hợp.
3. Định nghĩa giới hạn tải, ramp-up, steady state, spike, soak và stop conditions.
4. Đo p50/p95/p99 latency, successful throughput, error rate, bytes và tài nguyên.
5. Phân biệt bottleneck ở Nexus JVM, database, blob store, disk, network, proxy hoặc client.
6. So sánh cold-cache và warm-cache, read-heavy và mixed read/write.
7. Viết báo cáo benchmark có điều kiện thử, giới hạn, kết quả và quyết định capacity.

Các ví dụ dùng Nexus self-hosted và repository thử nghiệm. Không chạy stress test hoặc upload lớn vào Nexus production nếu chưa có change approval, giới hạn tốc độ và phương án dừng.

## 2. Mục tiêu và phạm vi của một bài load test

Trước khi chọn công cụ, ghi rõ câu hỏi cần trả lời:

- Nexus đáp ứng được 300 CI worker tải dependency đồng thời không?
- Docker pull p95 có giữ dưới 1,5 giây khi cache đã nóng không?
- Cache miss tới upstream có làm tăng latency toàn hệ thống không?
- Upload 500 MB có ảnh hưởng download của pipeline khác không?
- Blob store S3 có chịu được số request/byte dự kiến ở giờ cao điểm không?
- Sau khi thêm repository hoặc tăng component count, throughput thay đổi thế nào?

### 2.1. Phân biệt load, stress, spike và soak

| Loại test | Mục tiêu | Cách chạy | Kết thúc khi |
| --- | --- | --- | --- |
| Smoke | Kiểm tra script, auth và endpoint | Ít VU/RPS, vài phút | Luồng cơ bản thành công |
| Load | Đo ở mức tải dự kiến | Ramp tới target rồi giữ ổn định | Hết thời lượng và SLO đạt |
| Stress | Tìm giới hạn và mode suy giảm | Tăng tải theo bậc có giám sát | Chạm stop condition |
| Spike | Quan sát burst | Tăng nhanh lên mức đột biến rồi hạ | Tài nguyên/latency ổn định lại |
| Soak | Phát hiện suy giảm theo thời gian | Giữ tải vừa phải nhiều giờ | Hết cửa sổ hoặc có dấu hiệu nguy hiểm |
| Capacity | Xác định headroom và điểm vận hành | Chạy nhiều mức tải, so SLO | Xác định ngưỡng an toàn có dự phòng |

Load test trả lời hệ thống hoạt động ra sao trong điều kiện đã định. Stress test tìm giới hạn nhưng không đồng nghĩa phải làm Nexus crash. Dừng khi đã xác định điểm SLO không đạt, queue tăng không kiểm soát hoặc tài nguyên chạm ngưỡng bảo vệ.

### 2.2. Xác định SLO trước khi chạy

Ví dụ SLO lab:

| Chỉ số | Mục tiêu ví dụ | Ghi chú |
| --- | ---: | --- |
| Download metadata p95 | ≤ 500 ms | Tách theo format/endpoint |
| Download package p95 | ≤ 2 s | Nhóm file có size đã định |
| Upload 100 MB p95 | ≤ 10 s | Phụ thuộc network và storage |
| HTTP 5xx/timeout | < 0,1% | Không tính lỗi client test có chủ đích |
| Read availability | ≥ 99,9% trong cửa sổ thử | Kết hợp Status API và synthetic check |
| Host memory | Dưới giới hạn vận hành | Không chỉ nhìn heap |
| Blob store latency | Trong baseline đã thống nhất | Đo backend tương ứng |

Các số là ví dụ để luyện tập, không phải SLO mặc định hoặc cam kết của Sonatype. SLO production phải lấy từ nhu cầu consumer, kích thước artifact, vùng mạng, architecture và khả năng storage.

Không gộp latency download 1 KB và 2 GB vào một p95. Phân nhóm thao tác theo endpoint, format và size bucket để kết quả có ý nghĩa.

## 3. Chuẩn bị môi trường và dataset gần thực tế

### 3.1. Test environment phải tương đương ở các yếu tố ảnh hưởng

Ghi lại cấu hình cả Nexus và backend:

| Thành phần | Thuộc tính cần ghi |
| --- | --- |
| Nexus | Version/build, edition, topology, node count, enabled features |
| JVM | Java version, Xms/Xmx, direct memory, GC collector |
| Database | H2/PostgreSQL, version, vCPU/RAM, connection/latency |
| Blob store | File/S3/object store, region, volume type, IOPS, throughput |
| Network | Client-to-Nexus RTT, bandwidth, TLS, proxy/LB path |
| Reverse proxy | NGINX/Ingress/LB, body limit, timeout và buffering |
| Repository | Format, hosted/proxy/group, member order, policy |
| Dataset | Component count, asset count, blob count, total bytes |
| Client | Maven/npm/Docker/NuGet version, runner image, concurrency |

Nếu test dùng local disk trong khi production dùng S3, kết quả download/upload không thể dùng để dự đoán trực tiếp production. Nếu production có ba Nexus node nhưng lab có một node, cũng không thể giả định scaling tuyến tính.

Sonatype khuyến nghị PostgreSQL cho deployment phù hợp và yêu cầu kết nối Nexus tới database có latency thấp; profile sizing phân biệt số node, CPU/RAM và database theo profile. Không tự đổi topology hay database trong lúc benchmark so sánh. Xem [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html).

### 3.2. Dataset phải có phân bố, không chỉ có tổng dung lượng

Chuẩn bị dataset đại diện:

- Số repository theo format và type.
- Số component/package version.
- Số asset/blob trên component.
- Tổng bytes và số lượng blob nhỏ.
- Kích thước artifact P50/P90/P99, gồm file nhỏ, trung bình và lớn.
- Tỷ lệ metadata request so với download bytes.
- Tỷ lệ package hay dùng (hot) và ít dùng (cold).
- Tỷ lệ package đã có trong proxy cache và package phải fetch upstream.
- Số phiên bản, classifier, platform và Docker layer có thể tái sử dụng.

Ví dụ phân bố giả lập cho workload CI:

| Nhóm dữ liệu | Tỷ trọng theo request | Phân bố size | Mục tiêu |
| --- | ---: | --- | --- |
| Metadata/index | 35% | Thường dưới 100 KB | Version/dependency resolution |
| Package nhỏ | 35% | 100 KB–10 MB | Thư viện phổ biến |
| Package trung bình | 20% | 10–250 MB | Binary và toolchain |
| Artifact lớn | 8% | 250 MB–2 GB | Image/archive/layer |
| Upload/publish | 2% | 1 MB–1 GB | Release pipeline |

Đây chỉ là profile học tập. Thay tỷ trọng bằng dữ liệu đã ẩn danh từ request log, CI telemetry và Usage Center. Tỷ lệ theo request khác tỷ lệ theo bytes; một ít download lớn có thể chiếm phần lớn băng thông.

### 3.3. Không tạo tải bằng cách lặp một file duy nhất

Lặp cùng một URL khiến cache nóng rất nhanh và không đại diện cho lần restore đầu tiên của nhiều build. Dùng catalog URL có nhiều component/version/size; lấy mẫu theo phân phối xác định để các lần chạy có thể so sánh.

Tách hai kịch bản:

- **Warm cache:** dependency đã có trong proxy cache; đo khả năng phục vụ từ Nexus/blob store.
- **Cold cache:** một tập package test chưa có trong cache; đo Nexus fetch upstream, TLS/network outbound và lưu cache.

Không xóa cache production để tạo cold-cache test. Dùng proxy repository và upstream mock/test feed riêng; nếu dùng upstream công cộng, giới hạn tốc độ và tuân thủ policy của upstream.

### 3.4. Làm sạch và nạp dataset

1. Tạo repository test tách khỏi repository release.
2. Nạp component/asset bằng native package client hoặc API phù hợp.
3. Giữ danh sách URL/path và checksum cho mỗi artifact.
4. Kiểm tra quyền đọc/ghi của test identity.
5. Chạy một lượt warm-up riêng, ghi nhận cache state.
6. Khôi phục dataset hoặc tạo snapshot nhất quán giữa các lần test nếu cần so sánh cold cache.
7. Không dùng component production có license, secret hoặc dữ liệu nhạy cảm trong môi trường test không được bảo vệ.

## 4. Thiết kế workload theo ecosystem

Các package manager không tạo cùng một request pattern. Chọn thao tác đại diện và ghi rõ client version.

| Ecosystem | Consumer path cần mô phỏng | Workload |
| --- | --- | --- |
| Maven | Metadata/version lookup, POM, JAR/POM download | Resolve dependency graph và tải nhiều artifact |
| npm | Package metadata/packument và tarball | Install nhiều package, hot/cold scope |
| NuGet | Service index, registration metadata, nupkg | Restore solution có dependency trực tiếp/bắc cầu |
| PyPI | Simple index, project metadata, wheel/sdist | pip install với nhiều package/size |
| Docker/OCI | Manifest/index, config, layer blob | Pull nhiều image, shared layer và cold layer |
| Raw | Path-based file GET/PUT | Download release bundle, upload artifact lớn |

### 4.1. Read-heavy workload

CI consumer thường tạo burst khi nhiều job bắt đầu cùng lúc. Mô phỏng:

1. Nhiều client resolve metadata trong khoảng thời gian ngắn.
2. Tải dependency theo graph và kích thước khác nhau.
3. Có package được nhiều job cùng tải (hot object).
4. Có package chỉ được một job tải (cold object).
5. Một số job retry vì timeout/network interruption theo hành vi có kiểm soát.

Không đặt mọi VU cùng tải một URL nếu muốn đại diện package graph. Mỗi VU nên lấy một dependency manifest hoặc tập URL được seed sẵn.

### 4.2. Proxy cache miss

Cold-cache request bao gồm thời gian Nexus đi tới remote upstream. Nếu remote chậm, latency consumer tăng dù Nexus JVM và local blob store còn dư. Ghi lại:

- Cache hit/miss nếu có thể xác định từ log/telemetry.
- Remote upstream response time.
- Bytes nhận từ upstream.
- Số lần retry và HTTP status.
- Thời gian lưu cache và thời gian Nexus phản hồi client.

Không gộp cache-hit và cache-miss vào cùng percentile mà không phân loại. Một upstream public registry bị rate limit có thể làm sai lệch benchmark.

### 4.3. Docker/OCI layer reuse

Docker pull không đơn giản là tải một file image. Client có thể yêu cầu manifest/index, config và nhiều layer; layer dùng chung giữa image giúp cache reuse. Một image có 10 layer không tương đương 10 request cố định ở mọi client/runtime.

Dataset nên có image phần lớn layer mới, image chia sẻ base layer, manifest/index nhiều architecture, layer nhỏ/lớn và tag/digest lookup. Đo thời gian pull hoàn chỉnh và bytes thực nhận; request count đơn lẻ không phản ánh trải nghiệm.

### 4.4. Mixed read/write workload

Thêm tỷ lệ publish nhỏ để mô phỏng release trùng giờ CI:

- Upload Maven package vào hosted.
- npm publish vào npm hosted.
- Docker push các layer và manifest.
- Raw upload file release lớn.

Đặt publisher credential và repository test riêng. Không dùng endpoint overwrite release stable. Xác minh checksum và trạng thái repository sau mỗi lượt upload.

## 5. Chuyển workload thành giới hạn tải có thể kiểm soát

### 5.1. Virtual users và arrival rate

Hai mô hình phổ biến:

- **Closed workload (VU):** mỗi virtual user gửi request, chờ response rồi mới làm tiếp. Khi Nexus chậm, số request/giây tự giảm.
- **Open workload (arrival rate):** test tạo request theo tốc độ đặt trước, bất kể response chậm đến đâu. Mô hình này hữu ích để mô phỏng CI arrivals, nhưng cần kiểm soát dropped iterations và generator capacity.

Nếu mục tiêu là biết Nexus xử lý được 100 requests/giây ở latency nào, arrival rate giúp giữ tốc độ phát sinh độc lập với server. Nếu mô phỏng 200 CI worker làm việc liên tục, closed VU có thể gần hành vi thực hơn.

Ghi rõ mô hình đã dùng; không so sánh RPS của hai mô hình như cùng một phép đo.

### 5.2. Ramp-up, hold và ramp-down

Ví dụ thử load tăng dần:

| Giai đoạn | Mức tải | Thời gian | Mục đích |
| --- | ---: | ---: | --- |
| Warm-up | 5 VU | 5 phút | Kiểm tra connection/cache và script |
| Step 1 | 25 VU | 5 phút | Baseline thấp |
| Step 2 | 50 VU | 10 phút | Tải vừa |
| Step 3 | 100 VU | 15 phút | Tải dự kiến |
| Step 4 | 150 VU | 10 phút | Burst có kiểm soát |
| Cool-down | 5 VU | 5 phút | Quan sát recovery |

Đây là kịch bản minh họa, không phải giá trị sizing. Điều chỉnh số VU và thời lượng theo số pipeline consumer thực, thời gian build và capacity môi trường.

### 5.3. Stop conditions

Đặt stop condition trước khi test:

- HTTP 5xx/timeout vượt ngưỡng trong nhiều cửa sổ đo.
- p95/p99 vượt SLO liên tục.
- Database connection pool cạn hoặc query latency vượt giới hạn.
- Blob store/network throttling hoặc I/O wait tăng mạnh.
- Host/container memory gần limit, OOM event hoặc JVM Full GC liên tục.
- Queue tăng không kiểm soát hoặc Nexus status báo không writable.
- Upstream test feed trả 429/5xx liên tục.
- Test generator bị quá tải hoặc dropped iterations tăng.

Khi chạm stop condition, giảm tải/dừng generator trước, sau đó xác nhận Nexus hồi phục. Không tiếp tục stress test chỉ để tạo thêm dữ liệu.

## 6. Chọn công cụ và script load test

Có thể dùng k6, Gatling, JMeter hoặc công cụ nội bộ. Chọn công cụ mà team có thể giữ script, tái lập dữ liệu và xuất raw results.

### 6.1. Ví dụ k6 cho read workload

Script dưới đây chỉ GET các path trong repository lab. Chuẩn bị file urls.txt chứa một URL mỗi dòng và bảo đảm asset không nhạy cảm. Dùng environment variable từ secret store của runner.

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const lines = open('./urls.txt').split('\n');
const urls = lines.map((value) => value.trim()).filter((value) => value.length > 0);

export const options = {
  scenarios: {
    nexus_read: {
      executor: 'ramping-vus',
      startVUs: 2,
      stages: [
        { duration: '2m', target: 10 },
        { duration: '5m', target: 25 },
        { duration: '5m', target: 50 },
        { duration: '2m', target: 0 },
      ],
      gracefulRampDown: '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<1500', 'p(99)<3000'],
  },
};

export default function () {
  if (urls.length === 0) {
    throw new Error('urls.txt must contain at least one URL');
  }

  const index = (__VU * 17 + __ITER * 13) % urls.length;
  const response = http.get(urls[index], {
    headers: {
      Authorization: 'Basic ' + __ENV.NEXUS_BASIC_AUTH,
    },
    tags: { workload: 'nexus-read' },
    timeout: '30s',
  });

  check(response, {
    'status is 200': (res) => res.status === 200,
    'response has body': (res) => res.body && res.body.length > 0,
  });
  sleep(0.3);
}
```

Trong lab, tạo biến NEXUS_BASIC_AUTH từ secret store theo format user:password đã base64-encode, hoặc thay bằng cơ chế auth được runner bảo vệ. Không in biến ra log. Không dùng script này cho repository public nếu URL list chứa artifact production.

Script dùng ramping VU, không tạo arrival rate cố định. Sleep và số VU ảnh hưởng request rate; ghi lại cấu hình này cùng kết quả. URL list cần được phân tầng theo metadata, file nhỏ, file trung bình và file lớn nếu muốn so sánh từng bucket.

### 6.2. Tách test read và upload

Không bắt đầu bằng một script duy nhất vừa GET vừa upload dung lượng lớn. Tách giai đoạn:

1. Read-only smoke test.
2. Read load theo format.
3. Proxy cold-cache test.
4. Upload/write test trên hosted lab.
5. Mixed test sau khi từng nhánh chạy ổn định.

Với upload, dùng file test có kích thước xác định và concurrency thấp ban đầu. Đo bytes, duration, status, checksum và disk I/O. Tăng đồng thời chỉ khi đã xác minh body limit, temp storage, blob store quota và phương án dừng.

### 6.3. Tạo file test có kích thước xác định

Linux:

```bash
fallocate -l 100M upload-test-100m.bin
sha256sum upload-test-100m.bin
```

PowerShell:

```powershell
$path = "upload-test-100m.bin"
$stream = [System.IO.File]::Create($path)
try {
    $stream.SetLength(100MB)
}
finally {
    $stream.Dispose()
}
Get-FileHash $path -Algorithm SHA256
```

File sparse có thể không tạo I/O vật lý như dữ liệu thật. Khi cần benchmark băng thông/blob storage, tạo file có nội dung thực hoặc dùng dataset release đã được làm sạch.

## 7. Chỉ số phải thu thập

Không chỉ nhìn RPS. Thu thập ít nhất bốn nhóm: client, Nexus, host và backend.

### 7.1. Client-side

| Metric | Ý nghĩa |
| --- | --- |
| Request duration p50/p95/p99/max | Phân bố thời gian phản hồi |
| Successful RPS | Request thành công mỗi giây |
| Error rate theo status | Tách 401/403/404/429/5xx/timeout |
| Bytes sent/received | Throughput thực tế |
| Connection/TLS time | Tách overhead kết nối |
| Dropped iterations | Generator không phát sinh được tải dự kiến |
| Retry count | Nhận diện client che lỗi bằng retry |

### 7.2. Nexus và backend

Request log của Nexus ghi thời điểm, client IP, user ID, user-agent, status code, bytes sent và total response time. Đây là nguồn để đối chiếu request-level latency với kết quả ở client. nexus.log chứa startup/shutdown, warning, error và hoạt động hệ thống; file log nằm dưới data directory/log và được rotate theo cấu hình Sonatype. Xem [Logging](https://help.sonatype.com/en/logging.html).

Theo dõi thêm:

- Nexus JVM heap, GC pause, thread count, CPU và RSS.
- Database CPU, memory, active connections, query latency, I/O và lock wait.
- Blob store request latency, throughput, throttling và error.
- Disk throughput, IOPS, queue depth, await/latency và free space.
- Network bandwidth, RTT, packet retransmit, TLS handshake và connection reset.
- Reverse proxy/LB request duration, upstream duration, status và connection limit.
- Nexus status/readiness/writability.

### 7.3. Status API

Trong Nexus Repository 3, Status API có thể dùng để kiểm tra khả năng phục vụ:

```bash
curl --fail --silent --show-error \
  "https://nexus.example.internal/service/rest/v1/status"

curl --fail --silent --show-error \
  "https://nexus.example.internal/service/rest/v1/status/writable"
```

Status endpoint kiểm tra trạng thái nội bộ Nexus; không kiểm tra đầy đủ hardware, external database hoặc disk. Kết hợp monitoring chuyên biệt cho DB, storage và host. Xem [Status API](https://help.sonatype.com/en/status-api.html).

### 7.4. RPS, throughput và request count

Một component download có thể phát sinh nhiều HTTP request; Docker pull đặc biệt có nhiều manifest/config/layer requests. Không suy ra số download từ request count. Tách:

- Requests/second: tốc độ HTTP request.
- Successful requests/second: tốc độ request thành công.
- Bytes/second: throughput dữ liệu.
- Completed installs/pulls per minute: trải nghiệm consumer.
- Time to complete restore/pull: thời gian toàn transaction phía client.

Usage Center cung cấp request/component metrics cho quản trị viên nhưng nhiều metric không cập nhật realtime: phần lớn cập nhật trong vòng một giờ, monthly requests cập nhật theo ngày. Dùng load-test tool và request log cho số liệu tức thời; dùng Usage Center để quan sát xu hướng quy mô/licensing. Xem [Usage Metrics](https://help.sonatype.com/en/usage-metrics.html) và [Usage Center](https://help.sonatype.com/en/usage-center.html).

## 8. Phân tích bottleneck theo dấu hiệu

| Dấu hiệu | Bottleneck có thể | Bước kiểm tra |
| --- | --- | --- |
| Client p99 tăng, Nexus CPU thấp | Disk/network/upstream hoặc client path | Request log, network RTT, blob store latency |
| Warm cache nhanh, cold cache chậm | Remote registry, DNS/TLS hoặc egress | Upstream duration, retry, rate limit |
| JVM CPU cao, GC pause thấp | Compression, metadata processing, hot code | CPU profile/GC/request mix |
| GC pause/Full GC tăng cùng p99 | Heap pressure hoặc allocation burst | GC log, live set, task timeline |
| Thread count cao và BLOCKED | Lock/pool contention | Thread dump nhiều thời điểm |
| DB CPU/latency cao, Nexus thread chờ DB | Database bottleneck | Query/connection metrics, DB IOPS |
| Blob store latency cao | Disk/S3/network storage | Backend request metrics, IOPS, throttling |
| Upload chậm, download bình thường | Write path, body buffering, storage commit | Proxy logs, body size, blob write |
| Nhiều 429 từ upstream | Upstream quota/rate limit | Proxy config và upstream policy |
| RPS tăng nhưng successful RPS không tăng | Error/retry saturation | Status code, dropped iterations, queue |

### 8.1. I/O thường quan trọng hơn CPU

Sonatype nêu performance của Nexus Repository chủ yếu bị giới hạn bởi disk và network I/O; CPU vẫn ảnh hưởng các operation dài và thread count. Do đó, nếu CPU chưa cao nhưng latency lớn, hãy kiểm tra storage/network trước khi tăng CPU hoặc thread pool. Xem [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html).

### 8.2. Đừng tăng thread pool như bước đầu tiên

Tăng maximum threads có thể tăng concurrency bên trong Nexus và kéo theo nhiều request cùng truy cập database/blob store. Nếu downstream đang chậm, thread bổ sung có thể làm queue, connection pressure và memory tăng. Sonatype khuyên thận trọng với thay đổi thread pool vì mỗi thread có thể tăng workload concurrent. Điều chỉnh thread pool phải có hypothesis, test A/B và rollback. Xem [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html).

### 8.3. Database và blob store phải được đo riêng

Đừng chỉ quan sát Nexus JVM. Request latency cao có thể do PostgreSQL connection pool đầy/query chậm; PostgreSQL và Nexus ở khác region làm tăng RTT; blob store local volume hết IOPS; S3/object store bị throttling hoặc network egress chậm; proxy upstream chậm hơn Nexus.

Thay từng biến một khi làm A/B. Nếu đồng thời đổi heap, database size, blob store và thread pool thì không biết yếu tố nào cải thiện.

## 9. Sizing và cách dùng dữ liệu tham chiếu

Tài liệu System Requirements của Sonatype hiện công bố profile tham chiếu cho kiến trúc cloud-native:

| Profile | Request rate duy trì | Spike tham chiếu | Nexus node tối thiểu | vCPU/node | Memory/node |
| --- | ---: | ---: | ---: | ---: | ---: |
| XS | 100 RPS | 150–200 RPS | 1 | 4 | 16 GiB |
| S | 500 RPS | 900–1.200 RPS | 1 | 8 | 32 GiB |
| M | 4.000 RPS | 6.000–8.000 RPS | 3 | 8 | 32 GiB |
| L | 8.000 RPS | 12.000–16.000 RPS | 3 | 32 | 128 GiB |
| XL | 15.000 RPS | 50.000 RPS | 4 | 48 | 192 GiB |

Đây là profile tham chiếu cho kiến trúc và workload được Sonatype kiểm thử, không phải bảo đảm rằng một instance bất kỳ đạt cùng RPS. So sánh chỉ có ý nghĩa khi topology, database, blob store, network, dataset và request mix tương đồng.

Tài liệu cũng nêu CPU không phải giới hạn chính trong nhiều trường hợp; disk và network I/O thường quyết định hiệu năng. Các deployment HA phải đáp ứng yêu cầu tài nguyên cho từng node. PostgreSQL được khuyến nghị cho deployment phù hợp; H2 có giới hạn workload rõ ràng và không phù hợp để benchmark kiến trúc lớn hơn rồi suy rộng.

### 9.1. Lập capacity model từ workload

Ví dụ dự báo tải:

```text
Peak CI workers                = 120
Average requests per restore   = 80
Average restore duration       = 40 seconds
Expected restore arrival rate  = 30 restores/minute

Approximate request rate
  = 30 × 80 / 60
  = 40 requests/second
```

Phép tính này là trung bình lý thuyết trước khi cộng metadata retry, Docker layer, background task và burst alignment. Nhiều CI job bắt đầu cùng lúc có thể tạo peak cao hơn average. Đo transaction duration và request distribution thực tế trước khi chốt capacity.

### 9.2. Headroom

Không vận hành sát ngưỡng benchmark. Đặt target production dưới điểm bắt đầu vi phạm SLO, dành headroom cho release burst, cache miss, background task, node failover trong HA, database maintenance, storage latency spike và network degradation.

Chỉ định headroom theo dữ liệu failover/load test của architecture; không áp một tỷ lệ tùy ý cho mọi hệ thống.

## 10. So sánh kết quả qua nhiều lần chạy

### 10.1. Giữ nguyên điều kiện đo

Để so sánh cấu hình A/B, giữ nguyên Nexus version/build, dataset/content snapshot, client version/script revision, VU/arrival-rate, stage duration/random seed, cache state, network path/TLS/proxy/LB và monitoring interval.

Chỉ thay một biến chính như blob store type, database resources hoặc heap sizing. Ghi cả thay đổi phụ nếu bắt buộc.

### 10.2. Báo cáo không chỉ ghi average

| Run | Workload | Successful RPS | p50 | p95 | p99 | Error rate | Bytes/s | Ghi chú |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A | Warm metadata/read | 420 | 80 ms | 260 ms | 610 ms | 0,02% | 18 MB/s | Baseline |
| B | Warm metadata/read | 455 | 78 ms | 240 ms | 530 ms | 0,01% | 20 MB/s | Blob volume mới |
| C | Cold proxy miss | 120 | 500 ms | 3,2 s | 8,1 s | 0,4% | 9 MB/s | Upstream chậm |

Số liệu minh họa. p50 thể hiện trải nghiệm điển hình; p95/p99 cho thấy tail latency mà pipeline có thể gặp. Khi tải tăng, successful RPS có thể đi ngang trong khi latency/error tăng; đây là dấu hiệu saturation.

### 10.3. Lưu artifacts của benchmark

Mỗi run nên lưu:

- Test plan, script và git commit.
- Dataset manifest/checksum và cache state.
- Nexus version, configuration snapshot và topology.
- Load generator version/CPU/RAM.
- Raw result, summary, logs và dashboard snapshot.
- Request log window, server metrics và backend telemetry.
- Stop condition có bị kích hoạt không.
- Kết luận, giới hạn và người duyệt.

Không lưu credentials hoặc payload nhạy cảm trong benchmark artifact.

## 11. Kiểm soát rủi ro khi chạy tải

### 11.1. Ranh giới an toàn

- Chạy trong staging/lab có resource quota.
- Dùng repository, account và namespace test riêng.
- Dùng upstream mock hoặc nguồn được phép.
- Giới hạn VU, arrival rate, bandwidth và upload size.
- Chạy smoke test trước load test.
- Có người theo dõi dashboard và quyền dừng generator.
- Xác định stop condition và cửa sổ test trước khi bắt đầu.
- Không dùng dữ liệu chứa secret/license không được phép.

### 11.2. Tác động có thể lan ra ngoài Nexus

Load test proxy cold-cache có thể tạo request lên public upstream. Docker pull tiêu thụ băng thông; upload test có thể làm đầy temporary disk, blob store hoặc quota. Stress test database có thể ảnh hưởng hệ thống dùng chung.

Không chạy test từ laptop hoặc runner production với concurrency lớn mà không đo capacity của chính generator/network. Generator quá yếu sẽ trở thành bottleneck và làm kết quả sai.

### 11.3. Dừng và phục hồi

1. Dừng/ramp down generator trước.
2. Chờ request đang dở kết thúc hoặc timeout có kiểm soát.
3. Xác nhận Nexus status/readiness/writability.
4. Kiểm tra queue, database connections, blob store errors và disk space.
5. Xác nhận cache/test artifact không gây ảnh hưởng cho hệ thống dùng chung.
6. Lưu evidence ngay khi còn đầy đủ.
7. Chỉ dọn dataset test sau khi xác nhận task không còn ghi/đọc nó.
8. Ghi incident nếu có ảnh hưởng ngoài dự kiến.

## 12. Bài thực hành: đo tải mixed workload ở Nexus lab

**Bối cảnh:** Một Nexus lab có Maven hosted/proxy/group, npm proxy, Docker hosted/proxy và Raw hosted. Nhóm platform muốn biết hệ thống xử lý được đợt CI restore 50 worker đồng thời, có package hot/cold, Docker layer reuse và một lượng publish nhỏ hay không.

### Thực hiện

1. **Chốt mục tiêu:** viết SLO cho metadata, package download, Docker pull, upload, error rate và recovery.
2. **Inventory:** ghi version, node/topology, database, JVM, blob store, proxy/LB, network, repository và resource limits.
3. **Dataset:** chuẩn bị nhiều package size, version, Docker image/layer và URL list; ghi count/bytes/checksum.
4. **Warm/cold sets:** tách tập package trong proxy cache và tập chỉ có trong upstream test feed.
5. **Client mix:** chuẩn bị Maven/npm/NuGet/Docker/Raw clients theo tỷ trọng đã đo hoặc profile giả lập có giải thích.
6. **Generator check:** đo CPU/RAM/network của load generator; xác nhận có thể tạo target load mà không drop iterations.
7. **Smoke:** chạy 2–5 VU trong 2 phút, kiểm tra auth, status, checksum và response code.
8. **Baseline:** chạy read-only warm workload trong 10 phút; thu p50/p95/p99, RPS, bytes/s và Nexus/backend metrics.
9. **Ramp load:** tăng 10 → 25 → 50 VU theo stage; giữ 10–15 phút ở mức mục tiêu.
10. **Cold-cache:** chạy riêng với test upstream; ghi cache hit/miss, remote latency, upstream errors và retry.
11. **Docker reuse:** pull nhóm image có base layer dùng chung và nhóm image có layer riêng; đo thời gian pull và bytes.
12. **Mixed publish:** trên hosted lab, thêm số upload nhỏ theo giới hạn định trước; kiểm tra checksum sau upload.
13. **Spike/soak:** chạy spike ngắn rồi soak ở mức dưới SLO; chỉ thực hiện nếu hệ thống ổn định và stop condition chưa xảy ra.
14. **Analysis:** đối chiếu client result, request.log, nexus.log, JVM, database, blob store, disk và network trên cùng timeline.
15. **Bottleneck:** chọn một giả thuyết, thay một biến và chạy A/B với dataset/script/cache state giống nhau.
16. **Report:** nêu mức tải đã đạt, SLO, tail latency, error rate, headroom, giới hạn và khuyến nghị.
17. **Cleanup:** dừng task test, dọn dataset theo quy trình lab, lưu result và xác nhận Nexus hồi phục.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| PERF-01 | Có SLO và stop condition được duyệt | Test plan |
| PERF-02 | Dataset có size distribution và checksum | Dataset manifest |
| PERF-03 | Warm-cache/cold-cache tách riêng | Cache setup/evidence |
| PERF-04 | Test mix theo ecosystem được định nghĩa | Client/workload matrix |
| PERF-05 | Generator đủ capacity và không drop load ngoài ý muốn | Generator metrics |
| PERF-06 | Smoke test thành công trước load | Smoke report |
| PERF-07 | Đo p50/p95/p99, successful RPS, error và bytes/s | Raw test results |
| PERF-08 | Thu Nexus request logs và system metrics | Monitoring snapshot |
| PERF-09 | Thu database/blob/network/host metrics | Backend telemetry |
| PERF-10 | Stop condition được thực thi nếu chạm ngưỡng | Stop log hoặc test record |
| PERF-11 | Có phân tích bottleneck với evidence | RCA/performance report |
| PERF-12 | A/B chỉ thay biến chính và có thể tái lập | Script/config/dataset revision |
| PERF-13 | Nexus hồi phục và dataset test được xử lý | Status checks/runbook |

**Câu hỏi tự kiểm tra:** Vì sao 2.000 RPS khi GET một file nhỏ không đại diện cho Maven restore? Cache hit và cache miss khác nhau ở thành phần nào? Closed VU khác arrival-rate model ra sao? Vì sao phải đo p95/p99 thay vì chỉ average? Request count có bằng số component download không? Làm sao nhận ra load generator là bottleneck? Vì sao cần đo blob store và database riêng? Khi nào phải dừng stress test? Vì sao profile sizing của Sonatype không phải bảo đảm RPS cho mọi deployment?

Người học đạt yêu cầu khi thiết kế và chạy được workload có dữ liệu gần thực tế trong giới hạn an toàn, thu thập số liệu ở client/Nexus/backend, xác định bottleneck có bằng chứng và đưa ra kết luận capacity kèm điều kiện áp dụng.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): profile XS–XL, request throughput tham chiếu, CPU/I/O, memory, database và storage.
- [Sonatype — Performance Data](https://help.sonatype.com/en/nexus-repository-performance-data.html): báo cáo hiệu năng theo tính năng và task cụ thể.
- [Sonatype — Logging](https://help.sonatype.com/en/logging.html): nexus.log, request.log, trường response status/bytes/time và quản lý log.
- [Sonatype — Status API](https://help.sonatype.com/en/status-api.html): read readiness và writability; giới hạn của health status check.
- [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): cách đếm request, component và độ trễ cập nhật metric.
- [Sonatype — Usage Center](https://help.sonatype.com/en/usage-center.html): theo dõi mức sử dụng và quy mô deployment.
- [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): thread pool và tác động của tăng concurrency.
- [Grafana k6 — Scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/): mô hình VU, arrival rate và stages.
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/): tiêu chí pass/fail theo percentile và error rate.
