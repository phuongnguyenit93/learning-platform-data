# Triển khai và giám sát private location worker

Private location đưa điểm thực thi Synthetic test vào mạng do đội vận hành quản lý. Nhờ đó, Datadog có thể quan sát một API nội bộ, cổng quản trị riêng hoặc hành trình truy cập qua mạng doanh nghiệp mà các managed location trên Internet không tới được.

Điểm thực thi này cũng là một thành phần cần vận hành. Worker bị dừng, thiếu tài nguyên, mất DNS hoặc không gửi được kết quả có thể tạo ra khoảng trống quan sát. Nếu chỉ nhìn màu của bài kiểm tra ứng dụng mà không theo dõi bộ đo, người trực sẽ khó phân biệt ứng dụng hỏng với hệ thống kiểm tra đang hỏng.

Bài học trình bày cách triển khai một private location có thể kiểm chứng, theo dõi năng lực và xử lý lỗi theo từng đường liên lạc. Ví dụ chính dùng Linux container cho API tests; phần Kubernetes, browser tests và nâng cấp nêu những điều cần điều chỉnh. Các tên, subnet, tài nguyên và ngưỡng bổ sung trong ví dụ là giả định học tập, không phải cấu hình áp dụng cho mọi hệ thống.

## 1. Phân biệt location, worker và bài kiểm tra

Ba đối tượng có vai trò khác nhau:

| Đối tượng | Vai trò | Ví dụ |
| --- | --- | --- |
| Private location | Danh tính logic của điểm thực thi trong Datadog | `pl-hcm-internal-api` |
| Worker | Tiến trình/container thực thi công việc của location | `pl-hcm-api-a`, `pl-hcm-api-b` |
| Synthetic test | Định nghĩa request hoặc hành trình cùng assertion | Đọc sản phẩm mẫu từ Catalog nội bộ |

Worker lấy cấu hình bài kiểm tra từ Datadog qua HTTPS, thực thi trong mạng riêng rồi gửi kết quả về. Có thể chạy nhiều worker cho cùng một location. Datadog cung cấp cách cài đặt bằng container và Windows service. [Run Synthetic Tests from Private Locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

Hai worker dùng cấu hình của cùng location không tạo ra hai góc nhìn mạng độc lập chỉ nhờ có hai tiến trình. Chúng cùng tham gia phục vụ công việc của một điểm thực thi logic. Nếu cần quan sát từ hai site mạng khác nhau, hãy thiết kế hai location và gán bài kiểm tra phù hợp.

Cũng không đồng nhất private location worker với Datadog Agent:

- Worker chạy Synthetic tests.
- Agent có thể quan sát host/container và thu thập log.
- Ứng dụng đích phục vụ request do test tạo ra.

Một host có Agent hoạt động không chứng minh worker đang nhận và thực thi test. Ngược lại, worker báo cáo được kết quả không chứng minh host còn đủ bộ nhớ hoặc log đã được thu thập.

## 2. Hiểu hai đường mạng trước khi triển khai

Một private location cần ít nhất hai đường liên lạc có ý nghĩa vận hành.

```mermaid
flowchart LR
    DD["Datadog: cấu hình và kết quả"]
    W["Private location worker"]
    DNS["DNS của môi trường"]
    APP["API hoặc ứng dụng nội bộ"]
    ASSET["SSO, API phụ và tài nguyên giao diện"]

    W -->|"Lấy công việc, gửi kết quả qua HTTPS"| DD
    W -->|"Phân giải tên"| DNS
    W -->|"Thực thi Synthetic test"| APP
    W -->|"Nếu hành trình cần"| ASSET
```

Đường thứ nhất là **worker ↔ Datadog** theo các kết nối do worker khởi tạo. Đường thứ hai là **worker → ứng dụng và các phụ thuộc của hành trình**. Chúng có thể đi qua proxy, DNS, firewall và chứng chỉ khác nhau.

| Tình huống | Liên lạc Datadog | Truy cập ứng dụng | Điều có thể quan sát |
| --- | --- | --- | --- |
| Bình thường | Được | Được | Có kết quả mới và assertion được đánh giá |
| Egress Datadog bị chặn | Không được | Có thể vẫn được | Mất báo cáo hoặc không nhận bài mới |
| DNS nội bộ sai | Được | Không tới đúng đích | Worker vẫn báo cáo, test lỗi DNS/kết nối |
| Ứng dụng hỏng | Được | Tới được nhưng trả lỗi | Có kết quả thất bại với bằng chứng ứng dụng |
| Worker quá tải | Có thể vẫn được | Có thể vẫn được | Công việc được nhận chậm hoặc thực thi không ổn định |

Không cần mở một cổng công khai để Datadog chủ động gọi vào worker nhằm phân phối bài kiểm tra. Tuy nhiên, điều này không có nghĩa có thể chặn mọi egress: worker vẫn cần tới các endpoint Datadog của đúng site, DNS và những đích mà bài kiểm tra sử dụng.

Khi lập rule mạng, lấy danh sách endpoint từ tài liệu hoặc hướng dẫn cài đặt của **site đang dùng**. Không sao chép hostname intake của một tổ chức khác rồi mặc định dùng chung. Việc truy cập trang web Datadog được từ trình duyệt cá nhân cũng chưa chứng minh container tới được các endpoint cần thiết.

### Browser test có thể cần nhiều đích hơn URL đầu tiên

Một trang nội bộ có thể tải JavaScript từ CDN, chuyển hướng sang SSO rồi gọi API phụ. Worker tới được HTML chính nhưng không tới được SSO hoặc tài nguyên cần thiết sẽ tạo ra một hành trình không hoàn chỉnh.

Vì vậy, bản thiết kế nên ghi:

```text
Điểm bắt đầu: portal.internal.example.com
Xác thực:     sso.internal.example.com
API dữ liệu:  catalog.internal.example.com
Tài nguyên:   các host CSS/JS/font được ứng dụng sử dụng
Datadog:      endpoint được hướng dẫn cho site của tổ chức
DNS:          resolver mà môi trường container/pod thực sự dùng
```

Đây là danh sách phụ thuộc minh họa. Cần quan sát hành trình thật để xác định đích cần mở, không cho phép toàn bộ mạng chỉ vì bài kiểm tra có trình duyệt.

## 3. Thiết kế location theo góc nhìn và phạm vi tin cậy

Ví dụ bài học:

```text
Location:       pl-hcm-internal-api
Mục tiêu:       quan sát API nội bộ từ mạng ứng dụng tại HCM
Môi trường:     staging
Loại test:      HTTP và multistep API
Số worker:     2
Concurrency:   4 trên mỗi worker
Subnet đích:   10.42.16.0/24
Đội sở hữu:    platform-observability
```

Bài kiểm tra sản xuất nên có môi trường, quyền và dữ liệu tương ứng. Không gán production test vào worker staging chỉ vì worker đó có thể truy cập địa chỉ đích.

Một số câu hỏi cần trả lời trước khi cài:

| Quyết định | Điều cần làm rõ |
| --- | --- |
| Vị trí đặt worker | Cùng VPC, site doanh nghiệp, subnet riêng hay cluster nào? |
| Đường truy cập | Qua gateway/SSO giống người dùng nội bộ hay đi thẳng origin? |
| Đối tượng được kiểm tra | API, browser journey hoặc cả hai? |
| Phạm vi quyền mạng | Được tới subnet và host nào? |
| Người được gán test | Ai có thể khiến worker phát request trong mạng riêng? |
| Khả năng chịu lỗi | Cần tiếp tục đo khi một worker, node hoặc đường egress mất? |
| Ngân sách thực thi | Lịch chạy, CI burst, timeout và mức chậm nhận công việc chấp nhận được? |
| Người xử lý | Ai quản lý worker, secret, mạng và ứng dụng đích? |

Các worker cùng location cần có góc nhìn mạng tương đương. Nếu một worker dùng DNS khác hoặc thiếu CA, kết quả có thể thất bại ngẫu nhiên tùy worker nhận công việc. Trước khi gọi đó là lỗi chập chờn của ứng dụng, cần đối chiếu điều kiện giữa các worker.

Hai worker trên cùng host phù hợp để học về chia công việc nhưng không bảo vệ khỏi mất host. Khi cần chịu lỗi hạ tầng, phân bố replica trên các node hoặc miền lỗi phù hợp và kiểm tra đường mạng của từng nơi.

## 4. Tạo location và giữ đúng cấu hình được sinh

Trong Datadog, mở **Synthetic Monitoring → Settings → Private Locations**, tạo location, chọn API key và quyền truy cập, rồi sinh cấu hình. Lưu cấu hình gốc vào nơi quản lý secret trước khi dùng để cài worker. [Hướng dẫn tạo private location](https://docs.datadoghq.com/synthetics/platform/private_locations/#create-your-private-location).

Đặt tên và mô tả thể hiện góc nhìn thực thi, chẳng hạn:

```text
Name: pl-hcm-internal-api
Description: API probes từ mạng nội bộ HCM, môi trường staging
Tags:
  env:staging
  team:platform-observability
  region:hcm
  purpose:internal-api
```

Cấu hình sinh ra có thông tin định danh và vật liệu bí mật phục vụ liên lạc, giải mã hoặc mã hóa. Không thay nó bằng một JSON tự dựng chỉ gồm `site` và `concurrency`.

Một cách phân tách tài liệu triển khai:

| Thành phần | Nơi quản lý phù hợp |
| --- | --- |
| Image version/digest, CPU, memory, số replica | Cấu hình triển khai có kiểm soát phiên bản |
| Danh tính và secret của private location | Secret manager hoặc cơ chế secret được tổ chức quản lý |
| Subnet/host được phép kiểm tra | Chính sách mạng được xem xét cùng đội mạng |
| Danh sách test, lịch chạy, assertion | Cấu hình Synthetic test |
| Người sở hữu và runbook | Metadata và tài liệu vận hành |

Không đưa toàn bộ worker config vào repository, ticket hoặc lệnh có khả năng xuất hiện trong lịch sử dùng chung. Khi mount file, bảo đảm tiến trình trong container đọc được file nhưng không mở quyền đọc rộng chỉ để xử lý một lỗi permission.

Nếu cấu hình bị mất, không mặc định có thể tải lại đầy đủ mọi secret như ban đầu. Quy trình lưu trữ và khôi phục cần được chuẩn bị ngay khi tạo location, đồng thời kiểm soát ai được lấy cấu hình để thêm worker.

## 5. Cấu hình egress có chủ đích

Một worker có khả năng phát request từ mạng riêng cần được giới hạn đúng phạm vi. Quyền tạo hoặc sửa Synthetic test có thể trở thành quyền yêu cầu worker truy cập một đích trong mạng mà máy người dùng không trực tiếp tới được.

Từ worker `1.76.0`, `enableDefaultBlockedIpRanges` mặc định là true; các bản cũ có mặc định khác. IP private/reserved bị chặn cần được mở ngoại lệ bằng `allowedIPRanges`. Host trong `allowedDomainNames` bỏ qua kiểm tra IP, nên chỉ dùng khi kiểm soát DNS. [Private Location Network Security Hardening](https://docs.datadoghq.com/synthetics/platform/private_locations/network_security/).

Với subnet giả định trong bài, phần cấu hình bổ sung có thể là:

```json
{
  "enableDefaultBlockedIpRanges": true,
  "allowedIPRanges": {
    "4": ["10.42.16.0/24"]
  }
}
```

Đây là **đoạn bổ sung vào cấu hình đã sinh**, không phải toàn bộ file có thể dùng để khởi động worker.

Cách hiểu đúng đoạn này:

- Giữ cơ chế chặn các dải mặc định.
- Cho phép một ngoại lệ IPv4 phục vụ ứng dụng mẫu.
- Không tự tạo ra chính sách “chỉ được tới subnet này và không được tới bất kỳ địa chỉ công khai nào”.

Để giới hạn egress hoàn chỉnh, kết hợp firewall, security group, proxy hoặc NetworkPolicy phù hợp với môi trường. Xác minh cả việc tới ứng dụng mong muốn lẫn việc không tới các đích ngoài phạm vi.

Nếu đích chỉ có một IP ổn định, có thể xem xét ngoại lệ nhỏ hơn như `/32`. Nếu ứng dụng đổi IP thường xuyên qua service discovery, cần một thiết kế phù hợp với cách phân giải thực tế; việc cố định một IP cũ sẽ làm giám sát gãy sau khi scale hoặc rollout.

### Không chữa lỗi truy cập bằng cách tắt toàn bộ giới hạn

Một test tới `10.42.16.25` thất bại sau nâng cấp có thể do policy mới có hiệu lực. Cần đối chiếu cấu hình và log để thêm đúng ngoại lệ được phép, thay vì tắt toàn bộ giới hạn IP.

Tương tự, không dùng wildcard domain rộng nếu mục tiêu chỉ là một ứng dụng. Nếu cho phép một domain mà DNS có thể bị thay đổi ngoài phạm vi kiểm soát, ngoại lệ đó có thể mở tới một địa chỉ ngoài dự kiến.

Có hai câu hỏi cần kiểm chứng riêng:

```text
1. Worker có tới được đích hợp lệ không?
2. Worker có bị ngăn tới đích không hợp lệ theo chính sách không?
```

Một lần chạy thành công chỉ trả lời câu hỏi thứ nhất.

## 6. Chọn tài nguyên và concurrency theo loại test

`concurrency` là mức tối đa công việc được thực thi song song trên worker. Tăng nó không tạo thêm CPU, RAM hoặc tốc độ mạng.

Datadog đưa ra mức cơ sở cho container là `150 mCPU`, `150 MiB`; mỗi API/multistep run thêm khoảng `100 mCPU`, `200 MiB`, `100 MiB` disk; mỗi browser run thêm khoảng `800 mCPU`, `1 GiB`, `500 MiB` disk. Đây là mức định cỡ tham khảo, cần đo theo workload. [Dimensioning Private Locations](https://docs.datadoghq.com/synthetics/platform/private_locations/dimensioning/).

Với bốn API runs đồng thời trên một worker, phép tính tham khảo là:

```text
CPU:     150 mCPU + 4 × 100 mCPU = 550 mCPU
Memory:  150 MiB  + 4 × 200 MiB  = 950 MiB
Disk:                 4 × 100 MiB = 400 MiB cho phần theo run
```

Ví dụ Docker ở phần sau dùng giới hạn `1.5 CPU`, `1536 MiB` cho worker API để có khoảng dự phòng ban đầu. Đây không phải phép chứng minh mọi API test đều chạy tốt với tài nguyên đó; cần xem độ lớn body, JavaScript assertion, timeout và mức đồng thời thực tế.

Nếu chuyển cùng worker sang bốn browser runs, ước lượng đã khác hẳn:

```text
CPU:     150 mCPU + 4 × 800 mCPU = 3350 mCPU
Memory:  150 MiB  + 4 × 1 GiB
Disk:                 4 × 500 MiB
```

Không giữ nguyên giới hạn RAM của API worker rồi chỉ sửa loại bài kiểm tra.

### 6.1. Ước lượng tải trung bình để hiểu giới hạn

Một xấp xỉ hữu ích:

```text
Số slot bận trung bình
    ≈ tổng của (số lần chạy mỗi giây × thời gian chiếm slot mỗi lần)
```

Ví dụ có 30 API tests, mỗi test chạy một lần mỗi 60 giây, trung bình chiếm slot 2 giây:

```text
Tải trung bình ≈ 30 / 60 × 2 = 1 slot
```

Hai worker, mỗi worker concurrency 4, có tối đa tám slot danh nghĩa. Tuy nhiên, tải trung bình một slot không chứng minh luôn đủ tám slot. Test có thể cùng đến một lúc, CI có thể tạo burst, ứng dụng có thể chậm làm slot bị giữ lâu hơn hoặc một worker có thể mất.

Nếu ứng dụng chậm khiến duration tăng từ 2 lên 20 giây, cùng lịch chạy trên có thể cần khoảng mười slot trung bình theo xấp xỉ đó. Nhu cầu tăng dù số test không đổi.

### 6.2. Kiểm tra tải đỉnh và trạng thái mất một worker

Giả sử CI tạo thêm 80 runs, mỗi run chiếm slot 20 giây:

```text
Tổng công việc burst = 80 × 20 = 1600 slot-giây

8 slot danh nghĩa:
thời gian phục vụ xấp xỉ tối thiểu = 1600 / 8 = 200 giây

Nếu còn 4 slot:
thời gian phục vụ xấp xỉ tối thiểu = 1600 / 4 = 400 giây
```

Các con số chưa tính công việc định kỳ, chênh lệch duration và overhead. Đây là mô hình để nhận ra burst có thể tạo chậm nhận việc đáng kể; không phải mô phỏng chính xác scheduler Datadog.

Nếu mục tiêu là vẫn chạy kiểm tra quan trọng đúng hạn khi mất một worker, phải kiểm chứng năng lực còn lại đáp ứng workload cần giữ. Có thể giảm tải không quan trọng hoặc tách location dành cho CI khỏi location phục vụ giám sát định kỳ.

Tăng replica nhưng để tất cả cùng thiếu tài nguyên trên một node không tạo ra năng lực hữu ích. Tăng concurrency khi phần lớn slot đang chờ ứng dụng có thể giúp một mức nào đó, nhưng cũng có thể làm ứng dụng chịu thêm tải và tệ hơn.

## 7. Triển khai một worker Docker cho bài học

Các lệnh dưới đây dùng **Bash trên Linux host có Docker**. Chúng là hướng dẫn thực hành, không phải lệnh PowerShell. Trước khi chạy, chuẩn bị file cấu hình đầy đủ do Datadog sinh và thay placeholder image bằng phiên bản hoặc digest đã được kiểm tra.

Không dùng tag di động như bằng chứng rằng các worker đang chạy cùng một bản. Ghi lại image thực tế để có thể so sánh và rollback.

### 7.1. Bổ sung các tùy chọn vận hành

Ghép các trường sau vào cấu hình đầy đủ của location:

```json
{
  "concurrency": 4,
  "enableStatusProbes": true,
  "logFormat": "json",
  "enableDefaultBlockedIpRanges": true,
  "allowedIPRanges": {
    "4": ["10.42.16.0/24"]
  }
}
```

Giữ nguyên các trường định danh, site và secret được sinh. Không tạo key trùng khi ghép JSON.

Worker đọc file mặc định tại `/etc/datadog/synthetics-check-runner.json`. `enableStatusProbes` mở các endpoint `/liveness` và `/readiness`, mặc định cổng `8080`. Tham số trên lệnh khởi chạy được ưu tiên hơn file, nên cần kiểm tra cả hai nơi khi cấu hình thực tế khác mong đợi. [Private Locations Configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/).

Đối với Docker dạng một container có cơ chế chặn IP reserved, tài liệu yêu cầu capability `NET_ADMIN`. Chọn mode triển khai được hỗ trợ nếu môi trường không cho capability này; không mặc định có cùng mức bảo vệ khi bỏ quyền đó. [Cài private location bằng container](https://docs.datadoghq.com/synthetics/platform/private_locations/#install-your-private-location).

### 7.2. Chạy container

```bash
export PL_CONFIG='/srv/datadog-pl/pl-hcm-internal-api.json'
export PL_IMAGE='datadog/synthetics-private-location-worker:<WORKER_VERSION_DA_DUYET>'

test -f "$PL_CONFIG" || exit 1
docker pull "$PL_IMAGE"

docker run -d \
  --name pl-hcm-api-a \
  --restart unless-stopped \
  --cap-add=NET_ADMIN \
  --cpus="1.5" \
  --memory="1536m" \
  --mount "type=bind,source=$PL_CONFIG,target=/etc/datadog/synthetics-check-runner.json,readonly" \
  --log-driver=local \
  --log-opt max-size=20m \
  --log-opt max-file=3 \
  --health-cmd='wget -q -O /dev/null http://127.0.0.1:8080/liveness' \
  --health-interval=15s \
  --health-timeout=3s \
  --health-retries=3 \
  --health-start-period=45s \
  "$PL_IMAGE"
```

Lệnh không publish cổng `8080` ra host. Probe trong ví dụ truy cập loopback của chính container. Nếu cần hệ thống khác thăm dò, thiết kế đường truy cập phù hợp thay vì mở cổng health ra Internet.

Các tùy chọn `max-size`, `max-file` giới hạn log cục bộ theo cơ chế Docker local logging driver. Đây là cách tránh để log tăng không giới hạn trên host, không phải cấu hình retention của Log Management trong Datadog. [Docker local logging driver](https://docs.docker.com/engine/logging/drivers/local/).

Nếu host chưa được phép lấy image từ registry, cần chuẩn bị đường pull hoặc registry nội bộ. Điều đó khác với đường egress runtime của worker tới Datadog: image pull thành công chưa chứng minh worker sẽ nhận được công việc.

### 7.3. Kiểm tra từng lớp sau khởi động

```bash
docker ps --filter name=pl-hcm-api-a

docker inspect \
  --format 'status={{.State.Status}} restarts={{.RestartCount}} oom={{.State.OOMKilled}} image={{.Image}}' \
  pl-hcm-api-a

docker exec pl-hcm-api-a \
  wget -q -O /dev/null http://127.0.0.1:8080/liveness

docker exec pl-hcm-api-a \
  wget -q -O /dev/null http://127.0.0.1:8080/readiness

docker logs --since 10m --tail 100 pl-hcm-api-a
```

Đọc log trong phạm vi người vận hành được phép truy cập. Khi chuyển bằng chứng sang ticket, chỉ giữ thông tin cần điều tra và che dữ liệu nhạy cảm.

Kiểm tra tiếp trong Datadog:

1. Location và worker có bắt đầu báo cáo không?
2. Image version có đúng bản đã chọn không?
3. Một HTTP test nội bộ đơn giản có kết quả mới không?
4. Bài kiểm tra đó thực sự chạy ở location vừa triển khai không?
5. Status, body và độ trễ có phù hợp hợp đồng mẫu không?

Không dừng ở việc `docker ps` hiển thị container đang chạy. Một process đang tồn tại có thể không nhận được công việc; một health endpoint trả thành công cũng chưa chứng minh đường tới ứng dụng đích đúng.

### 7.4. Thêm worker thứ hai

Trên host hoặc miền lỗi thứ hai đã được chuẩn bị, dùng cùng cấu hình location và cùng image được duyệt, đặt tên worker/container thích hợp. Mỗi worker vẫn cần đủ tài nguyên cho concurrency của chính nó.

Đối chiếu:

```text
Giống nhau:
  location identity, site, secret, concurrency mong muốn
  image, CA cần thiết, chính sách đích hợp lệ

Cần xác minh tại từng nơi:
  DNS, route, proxy, firewall, CPU/RAM, đồng bộ thời gian
```

Không sao chép một file cấu hình thiếu hoặc dùng config thuộc location khác chỉ để container khởi động được.

Sau khi thêm, xác nhận Datadog thấy các worker dự kiến và workload được phục vụ ổn định. Việc có thêm container chưa tự chứng minh năng lực tăng tương ứng.

## 8. DNS, proxy và CA: ba nguồn khác biệt thường gặp

### 8.1. Kiểm tra DNS ở môi trường worker thực sự dùng

Một người chạy `curl` trên laptop thấy API hoạt động, nhưng worker trong container báo không tìm thấy tên. Hai bên có thể dùng resolver, search domain hoặc VPN khác nhau.

Đối với container/pod, cần xác định:

- Resolver mà workload đang dùng.
- Kết quả tên ứng dụng là IP nào.
- IP đó có nằm trong policy được phép không.
- Đường kết nối từ workload tới IP có tồn tại không.

Không dùng IP trực tiếp như cách sửa mặc định cho mọi lỗi DNS. Việc đó có thể bỏ qua virtual host, SNI, cân bằng tải hoặc cơ chế cập nhật endpoint.

Với browser tests, DNS còn phụ thuộc môi trường trình duyệt/container. Không mặc định một tùy chọn dành cho phân giải API test sẽ điều khiển giống hệt mọi request trong trình duyệt.

### 8.2. Tách proxy tới Datadog khỏi proxy tới ứng dụng

Một môi trường có thể cần proxy để đi Internet nhưng cần kết nối trực tiếp tới ứng dụng nội bộ. Hai lựa chọn trong worker là `proxyDatadog` cho liên lạc Datadog và `proxyTestRequests` cho request của test. [Proxy configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/#proxy-configuration).

Ví dụ thiết kế:

```text
Worker -> Datadog:
  đi qua egress proxy của doanh nghiệp

Worker -> catalog.internal.example.com:
  đi qua route nội bộ được phép

Worker -> SSO/CDN:
  theo chính sách của từng đích trong journey
```

Nếu đặt proxy sai phạm vi, worker có thể báo cáo được nhưng toàn bộ request nội bộ bị gửi ra đường không có route. Ngược lại, test có thể truy cập ứng dụng nhưng không gửi được kết quả về Datadog.

Khi thay proxy, kiểm tra lại cả hai đường. Không xem thành công ở một đường là bằng chứng cấu hình còn lại đúng.

### 8.3. Tạo trust đúng thay vì bỏ qua lỗi chứng chỉ

Nếu ứng dụng dùng CA nội bộ, container cần có vật liệu tin cậy phù hợp. Linux private location hỗ trợ mount chứng chỉ PEM vào `/etc/datadog/certs` để dùng khi test thực thi. [Private location root certificates](https://docs.datadoghq.com/synthetics/platform/private_locations/#root-certificates).

Phần mount bổ sung minh họa:

```bash
--mount "type=bind,source=/srv/datadog-pl/certs,target=/etc/datadog/certs,readonly"
```

Dòng này là tùy chọn ghép vào lệnh triển khai khi cần, không phải lệnh độc lập.

Kiểm tra tên host, hạn sử dụng và chuỗi CA trước khi thay đổi assertion hoặc cấu hình bỏ kiểm tra TLS. Nếu mục tiêu giám sát bao gồm khả năng truy cập tin cậy của ứng dụng, bỏ qua lỗi chứng chỉ sẽ làm mất một phần bằng chứng cần bảo vệ.

Chứng chỉ của ứng dụng và trust để worker liên lạc qua proxy tới Datadog có thể là hai vấn đề riêng. Cần xác định lỗi phát sinh ở kết nối nào thay vì đưa mọi chứng chỉ vào một thư mục rồi mặc định đã giải quyết.

## 9. Triển khai trên Kubernetes bằng Helm

Kubernetes phù hợp khi đã có nền tảng vận hành container, secret và policy. Việc tạo hai replica trong một Deployment chỉ là một phần của thiết kế: còn cần tài nguyên, khả năng phân bố node, probes và quyền mạng.

Chart chính thức hỗ trợ `configSecret`; Secret cần key `synthetics-check-runner.json`. `enableStatusProbes` trong chart phải đồng bộ với tùy chọn worker. [Giá trị cấu hình chart chính thức](https://raw.githubusercontent.com/DataDog/helm-charts/main/charts/synthetics-private-location/values.yaml).

### 9.1. Chuẩn bị Secret đúng key

Lệnh Bash minh họa cho namespace riêng:

```bash
kubectl create namespace synth-private

kubectl -n synth-private create secret generic pl-hcm-api-config \
  --from-file=synthetics-check-runner.json="$PL_CONFIG"
```

Trong môi trường vận hành, có thể dùng secret manager hoặc cơ chế đồng bộ secret thay cho thao tác thủ công. Không in Secret ra YAML rồi lưu cùng manifest thường chỉ vì dữ liệu trong `data` nhìn giống chuỗi mã hóa.

Kubernetes Secret dùng base64 cho biểu diễn dữ liệu; base64 không cung cấp tính bí mật. Cần RBAC, quản lý quyền đọc và bảo vệ lưu trữ phù hợp. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

### 9.2. Values minh họa cho mode một container

Cấu hình sau dành cho worker API như bài mẫu, dùng chart version được kiểm tra cùng worker image. Thay placeholder trước khi triển khai:

```yaml
replicaCount: 2

image:
  repository: datadog/synthetics-private-location-worker
  tag: "<WORKER_VERSION_DA_DUYET>"
  pullPolicy: IfNotPresent

configSecret: pl-hcm-api-config

enableStatusProbes: true

securityContext:
  capabilities:
    add:
      - NET_ADMIN

resources:
  requests:
    cpu: "1"
    memory: "1536Mi"
  limits:
    cpu: "1500m"
    memory: "1536Mi"

podDisruptionBudget:
  enabled: true
  minAvailable: 1
```

Concurrency 4, network policy của worker và bật status probes vẫn nằm trong file JSON được Secret chứa. Values không thay thế file đó.

Không dùng mức RAM này cho browser workload mà chưa định cỡ lại. Cũng cần bổ sung policy và cách phân bố replica theo môi trường; đoạn values không chứng minh hai Pod đã nằm trên hai node hoặc hai zone.

Lệnh cài đặt minh họa:

```bash
helm repo add datadog https://helm.datadoghq.com
helm repo update

export PL_CHART_VERSION='<CHART_VERSION_DA_DUYET>'

helm upgrade --install pl-hcm-api datadog/synthetics-private-location \
  --namespace synth-private \
  --version "$PL_CHART_VERSION" \
  --values ./pl-values.yaml \
  --wait \
  --timeout 5m

kubectl -n synth-private get pods -o wide
kubectl -n synth-private get events --sort-by=.lastTimestamp
```

Khi quản lý bằng GitOps, thể hiện cùng lựa chọn version, Secret và policy trong công cụ triển khai của tổ chức. Không tạo hai cơ chế cùng ghi đè một Deployment mà không biết nguồn cấu hình nào có quyền quyết định.

### 9.3. Cluster cấm capability cần mode phù hợp

Chart hiện có mode nhiều container tách worker, thực thi JavaScript và browser pool; yêu cầu image tương thích và cấu hình riêng. Mode này có cách áp dụng NetworkPolicy khác với firewall trong container. Hãy dùng hướng dẫn của đúng chart version, bao gồm DNS và CNI thực thi policy. [README của chart Synthetics Private Location](https://raw.githubusercontent.com/DataDog/helm-charts/main/charts/synthetics-private-location/README.md).

Không lấy values mode một container ở trên, xóa `NET_ADMIN`, bật hàng loạt tùy chọn hardening rồi mặc định browser tests và giới hạn egress vẫn hoạt động tương đương.

Tương tự, một NetworkPolicy được API server chấp nhận chưa chứng minh network plugin đang thực thi nó. Phải kiểm chứng hành vi truy cập sau triển khai.

## 10. Liveness, readiness và kết quả test là ba loại bằng chứng

| Tín hiệu | Điều nó giúp biết | Điều không nên suy ra |
| --- | --- | --- |
| Process/container running | Tiến trình đang tồn tại | Worker nhận và xử lý công việc bình thường |
| Liveness | Trạng thái sống theo endpoint worker | Ứng dụng đích đang khỏe |
| Readiness | Trạng thái sẵn sàng theo endpoint worker | Mọi test sẽ đạt assertion |
| Worker reporting | Có liên lạc/báo cáo quan sát được tại Datadog | Năng lực còn đủ hoặc nội dung ứng dụng đúng |
| Kết quả test mới | Có công việc đã được thực thi và trả kết quả | Các bài khác, vùng khác hoặc toàn bộ user đều khỏe |

Kubernetes dùng liveness thất bại để quyết định restart container; readiness thay đổi trạng thái sẵn sàng và quan hệ phục vụ traffic qua Service. Worker lấy công việc bằng polling, nên không mặc định việc Pod rời Service endpoints tự dừng mọi hoạt động nhận test của worker. [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Đây là điểm quan trọng: một readiness probe đúng hỗ trợ quản lý workload, nhưng không thay thế cơ chế dừng nhận việc, thời gian kết thúc công việc đang chạy và quy trình shutdown của worker version đang sử dụng.

Với Docker standalone, `--restart unless-stopped` xử lý việc container dừng theo restart policy. Nó không biến một healthcheck thất bại thành một cơ chế điều phối đầy đủ. Khi chủ động stop container, cần chủ động khởi động lại theo mục đích bảo trì. [Docker restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/).

Không tự viết liveness kiểm tra “API Catalog phải trả `200`”. Nếu Catalog hỏng, cách đó có thể khiến tất cả worker liên tục restart đúng lúc cần chúng thu thập bằng chứng. Sức khỏe của bộ đo và sức khỏe của mục tiêu cần được quan sát riêng.

## 11. Giám sát location bằng metric và trạng thái trong Datadog

Datadog có metric `synthetics.pl.*` cho private location. Các tín hiệu chính gồm:

| Metric | Cách dùng khi điều tra |
| --- | --- |
| `synthetics.pl.worker.running` | Số worker khả dụng được báo cáo |
| `synthetics.pl.worker.outdated` | Worker chạy image cũ có thể nâng cấp |
| `synthetics.pl.worker.remaining_slots` | Slot còn có thể nhận công việc |
| `synthetics.pl.worker.pulled_tests` | Công việc worker đã lấy |
| `synthetics.pl.awaiting_tests` | Công việc chờ được poll; phụ thuộc cấu hình fetch |
| `synthetics.pl.time_to_poll` | Từ lúc được lên lịch tới lúc worker poll, đơn vị giây |

Xem định nghĩa và loại metric trước khi chọn phép tổng hợp. [Synthetic Monitoring metrics: private locations](https://docs.datadoghq.com/synthetics/platform/metrics/#private-locations).

Không cộng tùy tiện mọi chuỗi theo worker, location, image và thời gian rồi gọi đó là “số worker hiện tại”. Một gauge cần cách tổng hợp phù hợp với tag và metadata thực tế. Kiểm tra một khoảng đã biết có đúng hai worker để hiểu giá trị hiển thị trước khi tạo cảnh báo.

### 11.1. Phân biệt thời gian chờ poll với thời gian ứng dụng phản hồi

Ví dụ:

```text
Công việc được lên lịch: 10:00:00
Worker poll được:        10:01:10
HTTP request bắt đầu:    sau khi worker chuẩn bị thực thi
HTTP request kết thúc:   600 ms sau khi request bắt đầu
```

Ứng dụng có thể trả lời nhanh trong lần request đó, trong khi hệ thống giám sát đã trễ hơn một phút so với lịch. Nếu chỉ xem HTTP response time, sẽ bỏ sót khoảng chậm trước thực thi.

Ngược lại, poll nhanh nhưng request kéo dài cho thấy cần điều tra đường tới ứng dụng hoặc chính ứng dụng. Hai loại thời gian không được dùng thay thế nhau.

Một dashboard nên đặt các chuỗi này gần nhau:

```text
Năng lực:      worker reporting, remaining slots, CPU/RAM
Phân phối:    time to poll, awaiting work
Thực thi:     test duration, loại lỗi, trạng thái assertion
Mục tiêu:     API latency, ứng dụng và phụ thuộc liên quan
```

### 11.2. Không coi thiếu dữ liệu là giá trị bằng không

Nếu metric reporting biến mất, “không thấy lỗi test mới” không có nghĩa ứng dụng đã hồi phục. Có thể worker không còn thực thi hoặc không gửi được kết quả.

Theo dõi độ mới của bằng chứng:

- Lần cuối worker/location báo cáo.
- Lần cuối bài kiểm tra quan trọng có kết quả.
- Khoảng thời gian không có dữ liệu.
- Thay đổi hạ tầng hoặc secret gần thời điểm mất tín hiệu.

Khi nhiều tín hiệu cùng phụ thuộc một đường egress tới Datadog, sự cố đường đó có thể làm cả log và metric từ môi trường mất. Cần có cách kiểm tra tại host, cluster hoặc hệ thống hạ tầng độc lập để điều tra.

## 12. Bật cảnh báo cho bộ đo trước khi giao vận hành

Khi tạo private location, Datadog có các monitor mặc định cho ngừng báo cáo, thiếu năng lực, image cũ và chậm poll. Theo tài liệu, chúng chưa có notification handle mặc định; phải cấu hình nơi nhận để có thông báo. [Private Location Monitoring](https://docs.datadoghq.com/synthetics/platform/private_locations/monitoring/).

Đừng dừng ở việc thấy monitor tồn tại. Cần quyết định đội nào nhận, sự cố nào cần đánh thức người trực và thông tin nào giúp họ xử lý.

### 12.1. Ngừng báo cáo

Thông điệp vận hành gợi ý:

```text
Location pl-hcm-internal-api không còn báo cáo.
Kiểm tra worker/container, host/node, egress tới Datadog,
DNS/proxy và thay đổi secret gần nhất.

Ảnh hưởng cần xác minh:
các Synthetic tests gán vào location có thể thiếu kết quả mới.

Owner: platform-observability
Runbook: liên kết nội bộ của đội
```

Không khẳng định “Catalog đã ngừng phục vụ” chỉ từ cảnh báo worker mất báo cáo. Cảnh báo này nói rằng bằng chứng giám sát có thể đã bị gián đoạn.

Với location cần hai worker để chịu lỗi, cân nhắc thêm tín hiệu giảm số worker so với mức mong muốn. Một worker vẫn báo cáo có thể giữ location ở trạng thái hoạt động nhưng mất dự phòng.

### 12.2. Thiếu slot hoặc chậm poll

Các biểu hiện cần kết hợp:

```text
remaining slots thấp kéo dài
+ time to poll tăng
+ số công việc chờ tăng hoặc có burst
+ tài nguyên/thời gian chạy thay đổi
```

Đây là hướng điều tra, không phải một biểu thức monitor bắt buộc. Ngưỡng và cửa sổ cần theo lịch chạy, tải CI và mức chậm phát hiện chấp nhận được.

Nếu CPU thấp nhưng slot đều bận chờ request timeout, thêm CPU đơn thuần có thể không giải quyết được vấn đề. Nếu CPU bị throttling và browser duration tăng, tăng concurrency có thể làm tình hình xấu hơn.

Nếu workload giám sát quan trọng bị ảnh hưởng vì CI, tách nơi thực thi hoặc điều chỉnh lịch và mức song song là một lựa chọn thiết kế. Không tự giả định scheduler có mức ưu tiên mà chưa cấu hình và kiểm chứng.

### 12.3. Image cũ

Cảnh báo image cũ cần dẫn tới quy trình xem xét phiên bản, khả năng tương thích và rollout. Không coi mọi bản cũ là một sự cố tức thì như mất toàn bộ worker, nhưng cũng không để cảnh báo tồn tại vô hạn.

Ghi rõ ai chịu trách nhiệm cập nhật. Một image có trình duyệt và các thành phần runtime cần được quản lý vòng đời tương ứng với môi trường đang dùng.

### 12.4. Kiểm tra đường thông báo

Trong môi trường học tập hoặc bảo trì được phép, tạo một tình huống kiểm soát để xác nhận:

1. Tín hiệu lỗi được nhìn thấy.
2. Monitor đổi trạng thái theo cấu hình.
3. Đúng nơi nhận có thông báo.
4. Người nhận mở được link và hiểu ảnh hưởng.
5. Có tín hiệu hồi phục khi điều kiện được khôi phục.

Không gửi nội dung bí mật trong notification. Thông báo nên dẫn tới kết quả và runbook có quyền truy cập thích hợp.

## 13. Thu thập log và tài nguyên của worker

Metric tích hợp ở cấp location không thay thế việc quan sát tài nguyên container/host. Hãy có tín hiệu cho:

| Lớp | Điều cần quan sát |
| --- | --- |
| Container/process | Restart, exit code, OOM, image đang chạy |
| CPU | Sử dụng, throttling hoặc thiếu CPU tại host |
| Memory | Working set, giới hạn, xu hướng tăng, OOM |
| Disk | Chỗ trống, log, dữ liệu tạm và áp lực I/O |
| Network | Lỗi kết nối, DNS, proxy, TLS |
| Kubernetes | Pending, evicted, node pressure, rollout |
| Worker | Khởi tạo, polling, thực thi, gửi kết quả và lỗi cấu hình |

Worker container ghi log ra stdout/stderr. Có thể dùng Datadog Agent để thu thập log container theo cơ chế phù hợp; cần cấu hình collection, tag và pipeline thay vì mặc định mọi dòng đã xuất hiện trong Log Explorer. [Docker log collection](https://docs.datadoghq.com/containers/docker/log/).

Dùng tag ổn định như `env`, `team`, tên location và nguồn triển khai để tìm được đúng worker. Giữ ID từng run, request ID và chi tiết có số lượng giá trị lớn trong log/result khi cần, thay vì biến mọi giá trị thành tag metric tùy tiện.

Một bộ log có ích không cần lặp toàn bộ cấu hình khi worker khởi động. Nên giữ đủ thông tin về version, lỗi và ngữ cảnh vận hành, đồng thời tránh body khách hàng hoặc credential.

Nếu dùng Docker local logging driver trong bài, chọn cách collection tương thích với driver và cách Agent truy cập runtime. Không mặc định một quy trình tail file dành cho driver khác sẽ đọc đúng dữ liệu.

Chi phí log cũng cần được quản lý: giữ lỗi có ý nghĩa và mức thông tin đủ điều tra; chỉ bật debug trong khoảng cần thiết, có người theo dõi việc tắt lại. Việc tăng retention không chữa được thiếu tag hoặc log không có ngữ cảnh.

## 14. Quy trình nâng cấp và thay thế worker

Một rollout tốt giữ được khả năng quan sát trong lúc đổi version.

### 14.1. Chuẩn bị trước rollout

Ghi nhận:

```text
Location ID và tên
Số worker mong muốn
Image/digest hiện tại
Cấu hình và nơi giữ secret
Concurrency trên mỗi worker
Workload bình thường và tải đỉnh
Health/reporting trước thay đổi
Một API test và browser test mẫu nếu có dùng browser
Image/cấu hình có thể quay lại
```

Xem thay đổi về mặc định mạng, quyền runtime, browser, option cấu hình và probes. Không chỉ đọc số version.

Nếu nâng qua một mốc thay đổi cơ chế chặn IP, kiểm tra các ngoại lệ ứng dụng cần dùng trước rollout rộng. Một config cũ có giá trị explicit và một config bỏ trống field có thể có hành vi khác khi đổi worker version.

### 14.2. Thay từng phần, xác nhận cả hai đường mạng

Một trình tự gợi ý cho location nhiều worker:

1. Bảo đảm các worker còn lại có năng lực giữ công việc quan trọng.
2. Đưa một worker mới lên với cùng danh tính location và version mới.
3. Xác nhận báo cáo, probes và kết quả test mẫu từ cấu hình mới.
4. Kiểm tra policy đích hợp lệ/không hợp lệ và hành trình phụ thuộc.
5. Thay dần các worker cũ theo cơ chế shutdown được version/runtime hỗ trợ.
6. Theo dõi metric sau rollout đủ để thấy các chu kỳ định kỳ và burst cần quan tâm.

Không dừng tất cả worker cũ ngay sau khi Pod mới chuyển sang Running. Nếu đang có bài trình duyệt dài, cần thời gian kết thúc phù hợp và hiểu cơ chế drain của mode triển khai.

Không mặc định một bài đang chạy sẽ được tiếp tục nguyên trạng ở worker khác sau khi tiến trình bị kill. Kiểm tra kết quả và hành vi retry thực tế thay vì dựa vào giả định về giao nhận đúng một lần.

### 14.3. Tiêu chí quay lại

Ví dụ tiêu chí cần dừng rollout hoặc quay lại:

- Worker mới không báo cáo hoặc lỗi xác thực với Datadog.
- Các test mẫu lỗi có hệ thống do DNS/CA/policy thay đổi.
- Browser crash hoặc OOM tăng sau nâng cấp.
- Polling delay tăng rõ dù tải tương đương.
- Mức bảo vệ mạng không còn đúng thiết kế.

Rollback cần khôi phục version **và cấu hình tương thích**. Đổi image về bản cũ nhưng giữ một option không được hỗ trợ có thể vẫn không chạy được.

Sau thay đổi secret, xác minh mọi worker đã nhận đúng phiên bản secret. Không xóa vật liệu cũ trong khi còn worker đang phụ thuộc mà chưa có kế hoạch thay thế rõ.

## 15. Runbook phân biệt lỗi bộ đo và lỗi mục tiêu

### Tình huống A: Không thấy worker reporting

Kiểm tra theo lớp:

```text
Container/service có tồn tại và đang chạy?
  -> Có restart, OOM hoặc lỗi khởi tạo?
  -> Đúng file config, quyền đọc, location và site?
  -> DNS và egress tới Datadog hoạt động?
  -> Proxy/CA, thời gian hệ thống và secret có thay đổi?
  -> Có kết quả test mới được nhận tại Datadog?
```

Nếu host còn truy cập được ứng dụng nhưng mất reporting, tập trung điều tra đường Datadog và worker. Chưa đủ bằng chứng để kết luận ứng dụng đã ngừng hoạt động.

### Tình huống B: Worker reporting, mọi API nội bộ lỗi DNS

Khả năng cần xem xét:

- Resolver hoặc search domain trong container/pod không đúng.
- DNS nội bộ không thể được truy cập từ subnet worker.
- Tên phân giải tới địa chỉ khác môi trường mong muốn.
- Các worker đang dùng cấu hình DNS không đồng nhất.

Đối chiếu kết quả từ chính môi trường workload. Việc laptop hoặc node host phân giải được chưa chứng minh namespace mạng của container/pod giống hệt.

### Tình huống C: API test đạt, browser journey thất bại

Xem từng bước và request của browser:

- Có đủ tài nguyên để khởi chạy và giữ browser không?
- SSO, JavaScript, font, ảnh và API phụ có được truy cập không?
- CA và DNS của môi trường browser có đúng không?
- Lỗi là locator/assertion hay browser/runtime crash?
- Version browser hoặc worker có vừa thay đổi không?

Không tự động vô hiệu CORS, kiểm tra chứng chỉ hoặc một assertion quan trọng để “sửa” hành trình. Trước hết phải biết điều kiện nào khác với đường truy cập cần quan sát.

### Tình huống D: time to poll tăng, HTTP latency vẫn bình thường

Xem lịch và nguồn công việc:

```text
Có CI burst hoặc nhiều test cùng lịch?
Có mất worker hoặc giảm concurrency?
Có request dài giữ slot?
Có worker lấy việc nhưng thực thi chậm do tài nguyên?
Có thay đổi CPU/memory limit hoặc node pressure?
```

Mục tiêu xử lý là đưa công việc được nhận và thực thi trong ngân sách quan sát. Không chỉ nâng ngưỡng response time của ứng dụng, vì ngưỡng đó không giải quyết thời gian chờ trước request.

### Tình huống E: Chỉ một phần kết quả thất bại ngẫu nhiên

So sánh worker version, node, DNS, CA, route và policy. Nếu một replica khác cấu hình, cùng một test có thể lúc đạt lúc không tùy nơi thực thi.

Đừng thêm fast retry như giải pháp cuối cùng trước khi hiểu nguyên nhân. Retry có thể giảm số lần cảnh báo nhưng không làm worker sai cấu hình trở thành đúng.

## 16. Thực hành kiểm chứng một location có thể vận hành

Bài thực hành dưới đây chỉ thực hiện trong môi trường được phép. Mục đích là thu được bằng chứng triển khai, không phải làm gián đoạn hệ thống thật.

### Bước 1: Viết sơ đồ và hợp đồng thực thi

Ghi location, môi trường, loại test, đích cần tới, đường Datadog, DNS và owner. Chọn một endpoint đọc đơn giản có dữ liệu mẫu ổn định.

Sản phẩm cần có: một mô tả chỉ rõ bài kiểm tra đang đại diện cho góc nhìn mạng nào.

### Bước 2: Triển khai worker đầu tiên

Dùng file cấu hình do Datadog sinh, image được duyệt và mức concurrency phù hợp. Bật probes, giới hạn log và tài nguyên.

Sản phẩm cần có:

```text
Container/Pod chạy
+ probes được kiểm tra
+ worker reporting
+ test nội bộ có kết quả mới
+ assertion đạt theo hợp đồng
```

Đây là chuỗi bằng chứng; không thay bằng một ảnh chụp container ở trạng thái Running.

### Bước 3: Bổ sung worker và đối chiếu cấu hình

Đưa worker thứ hai lên, xác nhận cùng location. Kiểm tra version, network và tài nguyên ở từng nơi.

Nếu hai worker nằm trên một host, ghi rõ bài thực hành chưa chứng minh chịu mất host.

### Bước 4: Kiểm chứng giám sát bộ đo

Theo dõi các metric reporting, slot và chậm poll. Thêm đúng nơi nhận cho monitor vận hành.

Tạo một thay đổi kiểm soát, chẳng hạn dừng một worker trong thời gian được chấp thuận, rồi xác nhận hệ thống thấy giảm năng lực. Khởi động lại và xác nhận hồi phục.

Nếu thử mất toàn bộ worker trong môi trường học tập, kiểm tra No Data/reporting và độ mới kết quả. Không diễn giải việc không có kết quả thất bại mới thành ứng dụng khỏe.

### Bước 5: Thử workload có giới hạn

Tăng một lượng công việc học tập đã xác định, quan sát duration, slot, tài nguyên và time to poll. Dừng ở giới hạn được đặt trước.

Sản phẩm cần có: một nhận xét có căn cứ về điểm nghẽn. Ví dụ “slot bị giữ do request dài” khác với “CPU throttling làm thực thi chậm”.

### Bước 6: Diễn tập thay version một worker

Giữ bản cũ có thể quay lại, thay một worker, chạy test mẫu và so sánh kết quả. Kiểm tra rằng việc thay version không mở rộng quyền mạng ngoài dự kiến.

Ghi lại điều kiện dừng rollout, người quyết định và bằng chứng phục hồi.

### Câu hỏi tự kiểm tra

- Location và worker khác nhau ở đâu? Hai worker cùng location tạo ra mấy góc nhìn logic?
- Vì sao container Running chưa chứng minh private location sẵn sàng phục vụ test?
- Khi worker mất reporting, có thể kết luận ứng dụng đích ngừng hoạt động không?
- Vì sao một API chạy nhanh vẫn có thể đi kèm time to poll rất cao?
- Tại sao tăng concurrency phải đi cùng định cỡ tài nguyên?
- Hai worker trên cùng node còn phụ thuộc chung những thành phần nào?
- Khi API test đạt nhưng browser test lỗi, cần kiểm tra những đích phụ thuộc nào?
- Ngoại lệ allowed IP có phải tự động tạo chính sách chỉ cho phép mọi traffic tới đúng danh sách đó không?
- Vì sao readiness của Kubernetes không nên được hiểu là một cơ chế drain hoàn chỉnh cho worker polling?
- Vì sao monitor mặc định tồn tại chưa đủ chứng minh người trực sẽ nhận được cảnh báo?

Một private location có thể giao vận hành cần nhiều hơn một tiến trình chạy được: phải thực thi từ đúng góc nhìn, giữ đúng phạm vi truy cập, có năng lực theo workload và liên tục tạo bằng chứng mới. Quan sát cả worker lẫn kết quả ứng dụng giúp đội vận hành biết khi nào dịch vụ gặp sự cố và khi nào hệ thống đo đang mất khả năng nhìn thấy sự cố đó.
