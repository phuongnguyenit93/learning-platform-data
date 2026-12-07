# Chuyển ứng dụng, SDK, token và dashboard theo từng giai đoạn

Chuyển dữ liệu sang InfluxDB phiên bản mới chỉ hoàn tất khi các thành phần đang sử dụng dữ liệu cũng hoạt động ổn định. Một máy chủ InfluxDB 2.x có thể đã nhận đủ dữ liệu nhưng ứng dụng vẫn ghi vào endpoint cũ, SDK vẫn dùng kiểu xác thực không còn hợp lệ, token không có quyền trên bucket, hoặc dashboard truy vấn nhầm database và retention policy. Vì vậy, hãy chuyển từng nhóm workload theo thứ tự có thể kiểm chứng: chuẩn bị tương thích, xác lập danh tính và quyền, chuyển ứng dụng/SDK, chuyển dashboard, rồi mới cắt hẳn luồng cũ.

Bài này lấy InfluxDB OSS 1.x chuyển sang InfluxDB OSS 2.10 làm đường đi chính. InfluxDB 2.10 vẫn có API tương thích 1.x để hỗ trợ giai đoạn chuyển tiếp. Các bước cụ thể có thể khác giữa OSS, Enterprise và Cloud; hãy xác nhận phiên bản, loại sản phẩm, client library và công cụ dashboard thực tế trước khi áp dụng. Những khái niệm `database`, `retention policy` (RP), `bucket`, organization và DBRP mapping được dùng theo đúng mô hình 1.x/2.x.

## 1. Mục tiêu và nguyên tắc chuyển đổi theo giai đoạn

Một hệ thống thường có nhiều loại consumer cùng truy cập InfluxDB:

- Ứng dụng backend ghi metrics, trạng thái thiết bị, sự kiện hoặc đọc dữ liệu để xử lý nghiệp vụ.
- Agent như Telegraf thu thập dữ liệu và gửi đến máy chủ theo chu kỳ.
- SDK/client library được nhúng trong service, job nền, script hoặc công cụ vận hành.
- Dashboard và hệ thống quan sát như Grafana, Chronograf hoặc dashboard tích hợp trong sản phẩm.
- Tác vụ định kỳ, cảnh báo và tích hợp ngoài có thể gọi API trực tiếp hoặc dùng chung credential với ứng dụng.

Không nên chuyển tất cả cùng lúc. Hãy tách từng consumer thành một đơn vị thay đổi có thể triển khai, kiểm thử và rollback độc lập. Một consumer chỉ được xem là đã chuyển khi cả đường ghi, đường đọc, quyền truy cập, truy vấn, giám sát và quy trình khôi phục của nó đã được kiểm tra.

Có hai đường kết nối có thể cùng tồn tại trong InfluxDB 2.x:

```text
Ứng dụng / SDK 1.x                       InfluxDB OSS 2.x
  /write, /query  --------------------->  API tương thích 1.x
  database + retention policy            DBRP mapping -> bucket
  InfluxQL, v1 credentials

Ứng dụng / SDK 2.x                       InfluxDB OSS 2.x
  /api/v2/write, /api/v2/query -------->  API v2
  organization + bucket                   token authentication
  line protocol, Flux

Grafana / Chronograf
  InfluxQL ---------------------------->  /query + DBRP mapping
  Flux -------------------------------->  API v2 + organization + bucket
```

Đường tương thích cho phép giữ ứng dụng cũ trong lúc chuyển dần. Đường API v2 là đích phù hợp cho code mới hoặc phần ứng dụng đã được nâng cấp. Hai đường này có thể truy cập cùng dữ liệu 2.x nếu được cấu hình đúng mapping, bucket và quyền.

## 2. Giai đoạn 0 — Lập danh mục consumer và phụ thuộc

Trước khi sửa cấu hình, lập một bảng cho từng ứng dụng, SDK và dashboard. Ghi nhận cả thông tin vận hành lẫn cách consumer tương tác với InfluxDB.

| Thông tin cần ghi | Ví dụ | Lý do cần biết |
|---|---|---|
| Tên consumer và owner | `telemetry-api`, nhóm Platform | Xác định người triển khai và người xác nhận |
| Phiên bản SDK/agent | `influxdb-client-go`, Telegraf | Kiểm tra endpoint và cơ chế xác thực được hỗ trợ |
| Endpoint hiện tại | `http://influx-v1:8086` | Biết URL, port, TLS, proxy và DNS cần thay đổi |
| API đang gọi | `/write`, `/query` hoặc API riêng | Chọn đường tương thích hay API v2 |
| Kiểu truy vấn | InfluxQL, Flux | Đánh giá khả năng giữ nguyên query hoặc phải chuyển đổi |
| Database/RP | `telemetry/autogen` | Đối chiếu với DBRP mapping và bucket đích |
| Hành vi truy cập | Chỉ ghi, chỉ đọc, đọc/ghi | Cấp quyền đúng phạm vi |
| Credential | User/password, API token, secret reference | Chuẩn bị xác thực và kế hoạch luân chuyển |
| Tần suất và tải | Số batch, kích thước batch, chu kỳ truy vấn | Chọn consumer canary và theo dõi tải |
| Phụ thuộc khác | Dashboard, alert, CQ, Kapacitor, webhook | Tránh bỏ sót luồng gián tiếp |

Đừng chỉ tìm chuỗi hostname trong source code. URL và token có thể nằm trong biến môi trường, Kubernetes Secret, Docker Compose, systemd unit, file cấu hình Telegraf, CI/CD variable, Grafana data source, secret manager hoặc cấu hình của một service trung gian. Cũng cần rà soát các script quản trị và tác vụ định kỳ, vì chúng thường không nằm trong đường triển khai ứng dụng chính.

Phân loại từng consumer thành một trong ba nhóm:

1. **Giữ tương thích tạm thời:** chưa thể sửa code hoặc đang chờ cửa sổ phát hành; tiếp tục dùng API 1.x và InfluxQL.
2. **Nâng cấp SDK, giữ logic nghiệp vụ:** đổi client library và cấu hình kết nối sang API v2, giữ nguyên cách tạo measurement/field/tag nếu schema không đổi.
3. **Nâng cấp cả truy vấn và mô hình sử dụng:** chuyển từ InfluxQL sang Flux, từ database/RP sang organization/bucket, đồng thời sửa cách chọn dữ liệu và quyền.

Tách ba nhóm này giúp tránh việc một ứng dụng phải thay đổi endpoint, SDK, query language, schema và credential trong cùng một lần phát hành.

## 3. Giai đoạn 1 — Chuẩn bị lớp tương thích và máy chủ đích

### 3.1. Xác nhận DBRP mapping trước khi chuyển client

API tương thích 1.x của InfluxDB 2.x vẫn nhận database và RP theo quy ước cũ. DBRP mapping sẽ định tuyến mỗi cặp database/RP đến bucket tương ứng. Nếu mapping sai, ứng dụng có thể nhận phản hồi ghi thành công nhưng dữ liệu nằm ở bucket không được dashboard đọc.

Với mỗi consumer 1.x, xác nhận:

- Database và RP trong cấu hình client có mapping tương ứng.
- RP mặc định được ánh xạ đúng nếu client không chỉ rõ RP.
- Mapping trỏ tới bucket có dữ liệu đã di chuyển và có retention phù hợp.
- Token hoặc v1 authorization có quyền trên đúng bucket đó.

Liệt kê mapping bằng CLI:

```bash
influx v1 dbrp list
```

Phần ánh xạ chi tiết và cách tạo bucket thuộc bài học DBRP riêng. Ở bước chuyển ứng dụng, điều quan trọng là kiểm tra mapping bằng chính database/RP mà consumer đang gửi, thay vì chỉ kiểm tra rằng một mapping bất kỳ tồn tại.

### 3.2. Hiểu giới hạn của API tương thích 1.x

InfluxDB OSS 2.10 cung cấp hai endpoint tương thích quan trọng:

| Endpoint | Phương thức | Vai trò |
|---|---|---|
| `/write` | POST | Nhận line protocol theo kiểu ghi của InfluxDB 1.x |
| `/query` | GET hoặc POST | Chạy truy vấn InfluxQL theo kiểu API 1.x |

Đây là lớp tương thích để chuyển dần workload, không phải bản sao đầy đủ mọi chức năng quản trị của InfluxDB 1.x. API InfluxQL tương thích không hỗ trợ mệnh đề `SELECT ... INTO`; phần lớn câu lệnh quản trị database cũng không được hỗ trợ, ngoại trừ một số lệnh như `DELETE` và `DROP MEASUREMENT`. Các ứng dụng phụ thuộc vào những câu lệnh này phải được chuyển sang API/CLI phù hợp hoặc thiết kế lại trước khi cắt máy chủ cũ.

InfluxDB 2.10 cũng không trực tiếp hỗ trợ một số giao thức ghi thay thế từng có trong 1.x như Graphite, CollectD, OpenTSDB, Prometheus và UDP. Nếu hệ thống đang nhận các giao thức này, dùng Telegraf làm lớp chuyển đổi sang line protocol và xác minh input/output plugin tương ứng.

### 3.3. Kiểm tra xác thực trước khi đưa traffic vào 2.x

InfluxDB 2.10 yêu cầu xác thực. Nếu máy chủ 1.x cũ đang chạy với `auth-enabled = false`, không được giả định ứng dụng sẽ tiếp tục ghi ẩn danh sau khi nâng cấp. Hãy bật xác thực và kiểm thử credential trên nguồn trước khi chuyển đổi. Tài liệu InfluxData cảnh báo rằng khi nâng cấp từ cấu hình không bật auth, client request tới 2.10 có thể bị bỏ qua mà không hiển thị thông báo từ chối rõ ràng.

Với nâng cấp tự động bằng `influxd upgrade`, InfluxDB 2.10 chuyển các user 1.x không phải admin có ít nhất một privilege cùng password và permission tương ứng vào kho xác thực tương thích 1.x. Hai nhóm không được tự động chuyển là:

- User 1.x có `admin = true`.
- User không phải admin nhưng chưa được cấp privilege nào.

Kiểm tra ở nguồn trước khi nâng cấp:

```sql
SHOW USERS
SHOW GRANTS FOR "grafana-reader"
```

Nếu dashboard đang dùng tài khoản admin, hãy tạo tài khoản chỉ đọc trước khi nâng cấp:

```sql
CREATE USER grafana-reader WITH PASSWORD '<password-from-secret-manager>'
GRANT READ ON "telemetry" TO "grafana-reader"
```

Thay tên database và user bằng giá trị thực tế. Không đưa password thật vào script được commit, ticket hoặc log. Sau nâng cấp, kiểm tra các authorization tương thích bằng:

```bash
influx v1 auth list
```

Nếu user không được chuyển hoặc nguồn chưa bật auth, tạo authorization tương thích trên 2.x theo đúng quyền cần thiết. Ví dụ cấp quyền đọc một bucket:

```bash
influx v1 auth create \
  --read-bucket <bucket-id> \
  --username grafana-reader
```

Với service ghi dữ liệu, thêm `--write-bucket <bucket-id>` cho bucket mà service đó cần ghi. Có thể lặp lại `--read-bucket` hoặc `--write-bucket` khi một credential thực sự cần nhiều bucket. Mỗi authorization cần được giới hạn theo nhiệm vụ của consumer.

## 4. Giai đoạn 2 — Chuyển token và quyền theo từng consumer

InfluxDB 2.x có hai khái niệm xác thực cần phân biệt:

- **API token 2.x:** credential cho API v2, CLI, SDK v2 và công cụ hỗ trợ token. Token gắn với một user và một tập quyền trên tài nguyên, thường là quyền đọc/ghi bucket.
- **V1-compatible authorization:** credential username/password cho API tương thích 1.x. Nó cho phép client cũ tiếp tục dùng quy ước xác thực v1.

Hai loại credential này không phải thông tin đăng nhập vào giao diện web. Username/password của tài khoản đăng nhập InfluxDB 2.x UI không thể thay thế username/password của v1 compatibility API.

Khi chạy `influxd upgrade`, user/password và quyền đủ điều kiện từ 1.x được chuyển vào kho xác thực tương thích 1.x. Điều đó không có nghĩa mỗi ứng dụng đã có sẵn một native API token 2.x. Service chuyển sang SDK v2 cần được cấp token riêng với quyền đọc/ghi bucket tương ứng.

### 4.1. Chọn loại credential phù hợp

| Consumer | Credential nên dùng | Phạm vi quyền điển hình |
|---|---|---|
| SDK/API v2 ghi metrics | API token 2.x | Write vào bucket được chỉ định |
| SDK/API v2 đọc dữ liệu | API token 2.x | Read bucket cần truy vấn |
| Grafana dùng Flux | API token 2.x | Read bucket và metadata cần cho truy vấn |
| Ứng dụng v1 chưa sửa code | V1-compatible authorization hoặc token theo Token scheme | Quyền trên bucket được DBRP mapping sử dụng |
| Dashboard dùng InfluxQL | API token hoặc v1-compatible username/password | Read-only trên bucket tương ứng |
| Công cụ quản trị | Token quản trị riêng | Chỉ cấp quyền quản trị cho operator được ủy quyền |

Tạo native API token có quyền đọc/ghi một bucket cụ thể bằng CLI:

```bash
influx auth create \
  --read-bucket <bucket-id> \
  --write-bucket <bucket-id> \
  --description "telemetry-api"
```

Token đọc riêng cho dashboard:

```bash
influx auth create \
  --read-bucket <bucket-id> \
  --description "grafana-readonly"
```

Các lệnh sử dụng host, organization và token quản trị từ CLI config hoặc biến môi trường. Hãy dùng token quản trị để tạo credential mới, sau đó đưa token mới vào secret store. Không dùng Operator token hoặc All Access token cho ứng dụng chỉ cần ghi một bucket hay dashboard chỉ cần đọc.

### 4.2. Xác thực ứng dụng 1.x trong giai đoạn tương thích

Với API tương thích 1.x, có thể dùng header token:

```http
Authorization: Token <INFLUX_API_TOKEN>
```

Client cũ chỉ hỗ trợ username/password có thể dùng Basic authentication hoặc query-string authentication với v1-compatible username/password. Nếu authorization chưa đặt password riêng, token có thể được dùng làm password theo quy tắc của API tương thích. Tránh truyền credential qua query string khi client hỗ trợ header, vì URL dễ xuất hiện trong access log, proxy log và telemetry.

Ví dụ kiểm tra một lệnh ghi vào endpoint 1.x tương thích:

```bash
curl --request POST \
  "https://influxdb-v2.example:8086/write?db=telemetry&rp=autogen&precision=ns" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'temperature,site=hcm value=31.2 1735689600000000000'
```

`db=telemetry` và `rp=autogen` phải khớp với DBRP mapping đã tạo. Dùng TLS trong môi trường thật; ví dụ chỉ minh họa cấu trúc request, không phải cấu hình mạng hoàn chỉnh.

### 4.3. Quản lý vòng đời token

Tạo một token riêng cho từng ứng dụng hoặc nhóm workload có cùng quyền. Lưu token trong secret manager hoặc kho secret của nền tảng triển khai; ứng dụng chỉ nhận token lúc chạy qua biến môi trường hoặc secret mount. Tránh ghi token trong source code, image container, dashboard JSON, file mẫu hoặc log.

Khi xoay token, triển khai theo thứ tự:

1. Tạo token mới với đúng quyền cần có.
2. Cập nhật secret store và rollout một instance canary.
3. Xác nhận canary đọc/ghi được và không có lỗi `401`/`403`.
4. Cập nhật các instance còn lại.
5. Quan sát một khoảng đủ dài để xác nhận credential cũ không còn được dùng.
6. Thu hồi token cũ và ghi nhận owner, mục đích, ngày tạo, ngày thu hồi.

Lưu ý phiên bản: từ InfluxDB OSS 2.9.0, token hashing được bật mặc định. Khi `influxd` khởi động với hashing, token chưa hash được chuyển sang dạng hash trên đĩa và chuỗi token gốc không thể khôi phục từ máy chủ. Client đang giữ token plaintext vẫn xác thực bình thường, nhưng người vận hành phải lưu các token cần thiết trước lần khởi động 2.9 đầu tiên. Đây là lưu ý cho vòng đời token khi nâng cấp 2.x; không nhầm việc này với quá trình chuyển user/password 1.x sang v1-compatible authorization.

## 5. Giai đoạn 3 — Chuyển ứng dụng và SDK

### 5.1. Lựa chọn đường chuyển cho từng service

Với một service cũ, có thể chuyển theo hai bước nhỏ:

1. Đổi endpoint sang máy chủ 2.x nhưng giữ client 1.x, InfluxQL và DBRP mapping. Đây là bước xác nhận dữ liệu, mạng và xác thực tương thích.
2. Trong một lần phát hành sau, đổi sang SDK v2, token v2, organization/bucket và Flux nếu cần. Khi đó, service không còn phụ thuộc database/RP cũ.

Nếu client library hiện tại đã hỗ trợ endpoint tương thích, có thể giữ nguyên code trong giai đoạn đầu. Tuy nhiên, mức hỗ trợ phụ thuộc ngôn ngữ, phiên bản package và các API mà ứng dụng gọi. Kiểm tra tài liệu của đúng thư viện; đừng suy ra rằng mọi phương thức của SDK 1.x đều được hỗ trợ chỉ vì thao tác ghi line protocol hoạt động.

InfluxDB v2 client libraries sử dụng API `/api/v2` và làm việc với InfluxDB 2.x. Một số thư viện v2 cũng hỗ trợ InfluxDB 1.8+ nhờ các endpoint tương thích được giới thiệu ở 1.8. Client v1 cũ dùng `/write` và `/query` có thể tiếp tục dùng với 2.x compatibility API khi DBRP và authorization đúng. Với thư viện dành cho InfluxDB 1.7 trở xuống, cần xác minh riêng tình trạng bảo trì và khả năng tương thích.

### 5.2. Các thay đổi cấu hình khi chuyển sang SDK v2

Khi chuyển từ SDK v1 sang SDK v2, các cấu hình thường thay đổi như sau:

| SDK/API 1.x | SDK/API 2.x |
|---|---|
| URL của máy chủ 1.x | URL của InfluxDB 2.x, gồm scheme/host/port/TLS |
| Database | Bucket |
| Retention policy | Retention đã cấu hình trên bucket; không còn là tham số lưu trữ riêng trong lệnh ghi v2 |
| Username/password | API token |
| Không có organization trong mô hình cũ | Organization hoặc organization ID |
| `/write` | `/api/v2/write` |
| `/query` với InfluxQL | `/api/v2/query` với Flux trong API v2 |
| Client writer/reader v1 | Client writer/query tương ứng của SDK v2 |

Đổi SDK không tự chuyển query InfluxQL sang Flux. Nếu ứng dụng chỉ ghi line protocol, thay đổi thường tập trung ở cấu hình endpoint, token, organization và bucket. Nếu ứng dụng có đọc dữ liệu, cần chuyển query và kiểm tra kết quả riêng.

### 5.3. Ví dụ ghi dữ liệu bằng API v2

Một request v2 ghi line protocol cần xác định organization, bucket và precision:

```bash
curl --request POST \
  "https://influxdb-v2.example:8086/api/v2/write?org=observability&bucket=telemetry&precision=ns" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'temperature,site=hcm value=31.2 1735689600000000000'
```

Khác biệt dễ bỏ sót là `bucket` và `org` thay cho `db` và `rp`. Kiểm tra precision của timestamp; gửi nanosecond timestamp với precision khác có thể làm dữ liệu lệch thời gian rất xa. Cần xác minh cả measurement, tag set, field type và timestamp sau khi chuyển.

Ví dụ rút gọn bằng Go v2 client:

```go
package main

import (
	"context"
	"log"
	"os"
	"time"

	influxdb2 "github.com/influxdata/influxdb-client-go/v2"
)

func main() {
	url := "https://influxdb-v2.example:8086"
	token := os.Getenv("INFLUX_TOKEN")
	org := "observability"
	bucket := "telemetry"

	client := influxdb2.NewClient(url, token)
	defer client.Close()

	writeAPI := client.WriteAPIBlocking(org, bucket)
	point := influxdb2.NewPoint(
		"temperature",
		map[string]string{"site": "hcm"},
		map[string]interface{}{"value": 31.2},
		time.Now(),
	)

	if err := writeAPI.WritePoint(context.Background(), point); err != nil {
		log.Fatalf("write point: %v", err)
	}
}
```

Ví dụ dùng writer blocking để lỗi ghi được trả về ngay tại lời gọi. Với writer bất đồng bộ, phải cấu hình error handler, theo dõi buffer và gọi flush/close đúng lúc dừng ứng dụng để không làm mất các batch còn trong bộ đệm. Không log token hoặc toàn bộ header khi xử lý lỗi.

### 5.4. Chuyển phần đọc dữ liệu và query language

Nếu muốn giữ InfluxQL trong thời gian chuyển tiếp, tiếp tục dùng API `/query` và DBRP mapping. Nếu muốn chuyển sang native API v2, viết lại truy vấn bằng Flux và truy cập bucket trực tiếp. Ví dụ:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "temperature")
  |> filter(fn: (r) => r.site == "hcm")
  |> filter(fn: (r) => r._field == "value")
  |> last()
```

So sánh kết quả query cũ và mới trên cùng time range, timezone, filter và aggregate. Kiểm tra các khác biệt về kiểu dữ liệu, null/missing field, cách group, thứ tự kết quả, giới hạn số dòng và độ chính xác timestamp. Một query trả về HTTP thành công chưa đủ chứng minh kết quả nghiệp vụ tương đương.

### 5.5. Chuyển Telegraf và agent ghi dữ liệu

Telegraf là một consumer quan trọng vì cấu hình output thường được triển khai độc lập với ứng dụng. Trong giai đoạn tương thích, `outputs.influxdb` có thể tiếp tục dùng database/RP và v1-compatible credentials. Khi chuyển native v2, dùng `outputs.influxdb_v2` với URL, token, organization và bucket.

Ví dụ cấu hình output v2:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influxdb-v2.example:8086"]
  token = "$INFLUX_TOKEN"
  organization = "observability"
  bucket = "telemetry"
```

Xác minh phiên bản Telegraf hỗ trợ plugin đang dùng và cách biến môi trường được mở rộng trong môi trường triển khai. Nếu Telegraf ghi qua proxy hoặc TLS nội bộ, kiểm tra CA/certificate chain và DNS từ chính máy chạy agent. Theo dõi buffer, dropped metrics, retry và thời gian flush sau khi đổi output.

## 6. Giai đoạn 4 — Chuyển dashboard và visualization

Dashboard thường là consumer chỉ đọc, nhưng có thể có ảnh hưởng lớn vì nhiều nhóm cùng phụ thuộc. Giữ dashboard hiện tại hoạt động qua compatibility API là cách giảm thay đổi trong đợt đầu. Sau khi dữ liệu và quyền ổn định, mới quyết định có chuyển query sang Flux hoặc chuyển nền tảng dashboard hay không.

### 6.1. Giữ dashboard InfluxQL hiện có

Tài liệu InfluxDB OSS 2.10 xác nhận dashboard và visualization tool hiện có có thể tiếp tục truy vấn thông qua API tương thích 1.x `/query`. DBRP mapping do quá trình upgrade tạo ra giúp InfluxQL định tuyến tới bucket. Nếu dashboard dùng tài khoản admin ở nguồn, hãy thay bằng user chỉ đọc có quyền trên database/bucket cần hiển thị.

Với Grafana, khi chọn InfluxDB OSS 2.x và InfluxQL, datasource cần:

- URL của máy chủ 2.x.
- Query language là InfluxQL.
- Database name đã được DBRP mapping.
- Token hoặc v1-compatible username/password.

Nếu dùng token authentication, Grafana cần giá trị token ở password field; trường user có thể là một chuỗi bất kỳ theo hướng dẫn datasource. Nếu dùng username/password, phải dùng v1-compatible authorization, không dùng thông tin đăng nhập UI của InfluxDB 2.x. Nhấn Save & Test và chạy thử một panel có query đơn giản trước.

Mỗi database/RP được dashboard sử dụng cần có mapping tới đúng bucket. Một panel có thể chạy được nhưng vẫn đọc sai dữ liệu nếu datasource mặc định trỏ nhầm database hoặc RP. Hãy kiểm tra cả dashboard có nhiều datasource, template variable, annotation và alert query.

### 6.2. Chuyển dashboard sang Flux

Nếu chọn Flux, datasource Grafana cần organization, default bucket và API token. Query phải đọc bucket bằng `from(bucket: ...)`, sau đó lọc time range, measurement, tag và field. Khi chuyển InfluxQL sang Flux, cần rà soát:

- `WHERE time` và range tương ứng, đặc biệt là mốc bắt đầu/kết thúc.
- Điều kiện tag/field, phép so sánh chuỗi và kiểu dữ liệu.
- Grouping, aggregation, selector và downsampling.
- Biến dashboard dùng để thay database, RP, measurement, tag hoặc field.
- Legend, alias, đơn vị đo, null handling và thứ tự series.
- Alert rule, annotation và panel lặp theo biến.

Không giả định query được chuyển tự động chỉ bằng cách đổi dropdown query language. Nên chuyển một panel đại diện, so sánh kết quả trên cùng khoảng thời gian rồi mới nhân rộng mẫu chuyển đổi cho các panel tương tự.

InfluxDB 2.10 UI Data Explorer tập trung vào Flux và không cung cấp cách truy vấn InfluxQL trực tiếp trong UI. Nếu cần giữ dashboard InfluxQL, dùng Grafana hoặc Chronograf với compatibility API. Dashboard definitions, datasource settings và query language là các phần riêng; việc API tương thích truy vấn được không đồng nghĩa mọi dashboard asset hoặc alert đã được chuyển sang mô hình mới.

### 6.3. Phân quyền dashboard

Tạo credential chỉ đọc cho dashboard. Token nên có quyền đọc đúng bucket và các metadata cần thiết cho query. Với InfluxQL, dùng v1-compatible authorization chỉ có quyền đọc. Không chia sẻ token ghi của Telegraf hoặc service backend cho Grafana.

Kiểm tra từ Grafana:

1. `Save & Test` thành công.
2. Một panel có query InfluxQL/Flux đơn giản trả về dữ liệu.
3. Time picker, refresh interval và template variables hoạt động.
4. Các dashboard có nhiều database/RP hoặc bucket được kiểm tra riêng.
5. Credential dashboard không thể ghi vào bucket nếu chỉ cần đọc.

## 7. Giai đoạn 5 — Canary, cutover và rollback

### 7.1. Chọn canary có phạm vi nhỏ

Chọn một service có owner rõ ràng, tải vừa phải và có thể xác định kết quả mong đợi. Chuyển endpoint/credential của service đó sang 2.x, sau đó xác nhận:

- Request ghi tới đúng bucket hoặc DBRP.
- Dữ liệu xuất hiện với measurement, tag, field và timestamp đúng.
- Query đọc trả về kết quả tương đương nguồn.
- Không tăng bất thường lỗi xác thực, timeout, retry, buffer đầy hoặc dropped point.
- CPU, memory, disk, write latency và query latency của máy chủ vẫn trong giới hạn vận hành.

Chỉ mở rộng sang nhóm tiếp theo sau khi canary ổn định trong một khoảng thời gian đủ bao phủ chu kỳ ghi, chu kỳ batch và các truy vấn định kỳ của consumer đó.

### 7.2. Dual-write và đối chiếu dữ liệu

Nếu cần dual-write trong thời gian chuyển đổi, ghi cùng một logical event tới hai hệ thống bằng cùng measurement, tag set, field set và timestamp. Theo dõi lỗi độc lập cho từng đích; một đích ghi thành công không có nghĩa đích còn lại cũng thành công.

Không để hai pipeline cùng ghi lặp vào một bucket đích ngoài ý muốn. InfluxDB nhận diện point bằng measurement, tag set và timestamp; khi ghi lại cùng identity, field có thể được hợp nhất/ghi đè theo quy tắc duplicate point. Điều này có thể che giấu lỗi retry hoặc hai writer cùng hoạt động. Hãy xác định rõ consumer nào là writer có thẩm quyền trong từng giai đoạn.

Đối chiếu dữ liệu bằng các tiêu chí có thể lặp lại:

| Tiêu chí | Cách so sánh |
|---|---|
| Khoảng thời gian | Timestamp nhỏ nhất/lớn nhất trong cùng cửa sổ |
| Số liệu đại diện | Count, min, max, mean hoặc last theo measurement/field |
| Phân nhóm | So sánh theo tag như site, device, region |
| Độ trễ | Thời gian từ lúc phát sinh đến khi query thấy point |
| Tính đầy đủ | Tìm khoảng trống theo chu kỳ ingest và batch |
| Lỗi ghi | HTTP error, retry, dropped point, buffer backlog |

Đừng chỉ so sánh tổng số point trên toàn bucket; dữ liệu có thể khác nhau theo measurement hoặc tag mà tổng số vẫn gần giống nhau.

### 7.3. Cutover theo nhóm

Thứ tự thường dễ kiểm soát là:

1. Chuyển một writer canary và xác nhận dữ liệu.
2. Chuyển các writer cùng nhóm theo từng đợt.
3. Chuyển reader/API consumer sau khi xác nhận dữ liệu đích.
4. Chuyển dashboard và alert datasource sau khi query đã được xác nhận.
5. Theo dõi toàn bộ luồng cũ; chỉ thu hồi credential và tắt endpoint cũ sau khi không còn consumer phụ thuộc.

Trong mỗi đợt, lưu lại endpoint cũ, secret reference cũ, phiên bản cấu hình và mốc cutover. Nếu phát sinh sự cố, rollback cấu hình consumer về endpoint cũ theo quy trình đã diễn tập.

Rollback sau khi đã ghi vào 2.x cần có kế hoạch dữ liệu. Nếu quay lại nguồn 1.x mà không đồng bộ các point phát sinh sau cutover, dashboard và ứng dụng sẽ thiếu dữ liệu mới. Trước khi cutover, quyết định cách xử lý khoảng dữ liệu này: tiếp tục dual-write trong thời gian rollback, replay line protocol từ đích, hoặc có một quy trình đối soát và nạp bù đã được kiểm thử. Không xóa dữ liệu nguồn hay thu hồi credential cũ trước khi hết cửa sổ rollback.

## 8. Kiểm tra sau mỗi đợt chuyển

Sử dụng cùng một bộ kiểm tra cho mọi consumer để dễ so sánh giữa các đợt.

| Lớp | Kiểm tra | Điều kiện đạt |
|---|---|---|
| Kết nối | DNS, TCP, TLS, URL, port | Consumer kết nối tới đúng instance |
| Xác thực | Token hoặc v1 authorization | Credential hợp lệ, không có lỗi `401` |
| Phân quyền | Thử đọc/ghi theo vai trò | Hoạt động đúng quyền; thao tác ngoài phạm vi bị từ chối |
| Định tuyến | DBRP hoặc org/bucket | Điểm ghi và truy vấn tới đúng bucket |
| Dữ liệu | Measurement, tags, fields, timestamp | Không sai schema hoặc precision |
| Truy vấn | InfluxQL/Flux | Kết quả tương đương trong cùng time range |
| Hiệu năng | Latency, throughput, queue/buffer | Không có suy giảm ngoài ngưỡng vận hành |
| Dashboard | Panels, variables, alerts | Hiển thị và cảnh báo đúng |
| Khôi phục | Rollback/replay | Có thể khôi phục mà không bỏ sót khoảng dữ liệu |

Một đợt chỉ được đánh dấu hoàn tất khi owner ứng dụng, owner dữ liệu và người phụ trách vận hành cùng xác nhận. Ghi lại phiên bản SDK, URL, loại credential, bucket, query language, thời điểm chuyển và kết quả kiểm thử trong hồ sơ triển khai.

## 9. Các lỗi thường gặp khi chuyển ứng dụng và dashboard

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| 401 Unauthorized | Token sai, hết hiệu lực, thiếu header hoặc dùng nhầm UI password | Kiểm tra secret reference, `Authorization` scheme và loại API đang gọi |
| 403 Forbidden | Credential hợp lệ nhưng thiếu quyền trên bucket hoặc metadata | Kiểm tra read/write bucket scope và v1 authorization grants |
| 404 hoặc truy vấn rỗng | Sai URL, database/RP không có DBRP mapping, hoặc bucket chưa có dữ liệu | Kiểm tra endpoint, `influx v1 dbrp list` và bucket đích |
| Ghi thành công nhưng dashboard rỗng | Dashboard đọc DBRP khác hoặc query dùng sai time range | Đối chiếu DB/RP, mapping, time picker và query trực tiếp |
| Timestamp lệch xa hiện tại | Client gửi precision khác với tham số `precision` | Kiểm tra nanosecond/microsecond/millisecond/second ở writer |
| Một số panel lỗi sau khi chuyển Flux | Query, variable hoặc group key chưa được chuyển tương đương | Kiểm tra từng panel trên cùng time range, tag filter và aggregate |
| Dashboard bị từ chối sau upgrade | Dashboard đang dùng admin user không được migrate | Tạo user/token chỉ đọc và cập nhật datasource |
| Ứng dụng cũ không xác thực được | Nguồn chưa bật auth hoặc chưa tạo v1 authorization | Tạo authorization tương thích và cập nhật cấu hình client |
| Batch ghi bị mất khi restart | Async writer chưa flush/close hoặc buffer bị đầy | Xử lý lifecycle writer, error handler, retry và buffer metrics |
| Rollback làm thiếu dữ liệu mới | Nguồn cũ không nhận các point đã ghi sau cutover | Replay hoặc đồng bộ khoảng thời gian sau cutover trước khi quay lại |

Nếu dùng query-string authentication, credential có thể lọt vào access log, proxy log hoặc lịch sử URL. Chuyển sang header authentication khi client hỗ trợ và xoay token nếu nghi ngờ secret đã bị lộ.

## 10. Ví dụ kế hoạch chuyển đổi một hệ thống telemetry

Giả sử một hệ thống có ba consumer: `collector` dùng Telegraf để ghi, `telemetry-api` dùng Go SDK để ghi/đọc, và Grafana đọc InfluxQL để hiển thị dashboard.

| Đợt | Consumer | Thay đổi | Xác minh trước khi tiếp tục |
|---|---|---|---|
| Chuẩn bị | Toàn hệ thống | Kiểm kê DB/RP, SDK, URL, credentials; tạo bucket và DBRP; kiểm tra auth | Mapping, retention và quyền đúng |
| 1 | Grafana | Giữ InfluxQL, đổi URL và datasource credentials sang v1 auth/token chỉ đọc | Save & Test, panels, variables, alerts |
| 2 | Telegraf | Đổi output sang `outputs.influxdb_v2` và token ghi bucket | Buffer, dropped metrics, write latency, point trong bucket |
| 3 | `telemetry-api` writer | Nâng Go SDK sang v2, cấu hình org/bucket/token | Lỗi ghi, schema, timestamp, query đối chiếu |
| 4 | `telemetry-api` reader | Chuyển query InfluxQL sang Flux theo từng use case | Kết quả nghiệp vụ và latency |
| 5 | Dọn dẹp | Thu hồi v1 credentials không còn dùng, đóng endpoint cũ theo kế hoạch | Không còn request từ consumer cũ; rollback window kết thúc |

Thứ tự này chỉ là ví dụ. Nếu dashboard là công cụ vận hành quan trọng, có thể giữ nguyên dashboard trong suốt quá trình để quan sát canary. Nếu Grafana đang dùng tài khoản admin, phải thay credential chỉ đọc trước khi chuyển datasource. Nếu service đọc/ghi có phụ thuộc query phức tạp, có thể cần tách writer và reader thành hai đợt phát hành.

## 11. Checklist triển khai

### Trước khi chuyển

- [ ] Đã lập danh sách ứng dụng, SDK, Telegraf, dashboard, alert và script.
- [ ] Đã ghi nhận endpoint, API path, query language, DB/RP và quyền từng consumer.
- [ ] Đã xác nhận phiên bản InfluxDB đích và mức tương thích của từng client library.
- [ ] Đã tạo/kiểm tra DBRP mapping và bucket đích.
- [ ] Đã bật và kiểm thử authentication; xác định user nào sẽ không được migrate tự động.
- [ ] Đã tạo credential chỉ có quyền cần thiết cho app writer, reader và dashboard.
- [ ] Đã lưu token/secret cần thiết trong secret manager và xác định quy trình rotate.
- [ ] Đã chuẩn bị test data, query đối chiếu và tiêu chí rollback.

### Trong khi chuyển

- [ ] Chuyển một consumer canary trước.
- [ ] Kiểm tra DNS, TLS, endpoint, token và quyền truy cập.
- [ ] Xác minh điểm ghi nằm trong bucket đúng và có timestamp/field/tag đúng.
- [ ] So sánh query cũ/mới trên cùng khoảng thời gian.
- [ ] Theo dõi latency, lỗi ghi, retry, buffer, dropped metrics và tải máy chủ.
- [ ] Chuyển dashboard và alert sau khi datasource được xác minh.
- [ ] Ghi lại mốc cutover và cách replay dữ liệu nếu rollback.

### Sau khi chuyển

- [ ] Xác nhận không còn consumer phụ thuộc endpoint/credential cũ.
- [ ] Thu hồi token và authorization cũ theo từng nhóm đã xác minh.
- [ ] Lưu hồ sơ mapping, token owner, SDK version và cấu hình datasource.
- [ ] Kết thúc rollback window và xử lý nguồn cũ theo chính sách lưu trữ.

## 12. Kết luận kỹ thuật

Trong migration InfluxDB 1.x sang 2.x, API tương thích 1.x và DBRP mapping tạo cầu nối cho ứng dụng, SDK và dashboard cũ. Cầu nối này cho phép chuyển traffic theo từng nhóm trong khi nhóm khác vẫn hoạt động. Khi nâng cấp native sang SDK/API v2, cấu hình kết nối chuyển sang token, organization và bucket; truy vấn đọc có thể cần viết lại sang Flux. Quyền truy cập phải được thiết kế theo vai trò của từng consumer, đặc biệt là dashboard chỉ đọc và ứng dụng chỉ ghi.

Cutover chỉ an toàn khi đã xác minh kết quả ghi, kết quả truy vấn, quyền, hiệu năng và cách xử lý dữ liệu phát sinh trong thời gian rollback. Sau đó mới thu hồi credential cũ và kết thúc giai đoạn tương thích.

## Tài liệu tham khảo

- [InfluxDB OSS v2 — Automatically upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/automatic-upgrade/) — user migration, dashboard compatibility, authentication và các giới hạn khi nâng cấp.
- [InfluxDB OSS v2 — Manually upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/) — DBRP, authorization, bucket và các bước migration thủ công.
- [InfluxDB OSS v2 — InfluxDB 1.x compatibility API](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/) — endpoint `/query`, `/write` và cơ chế xác thực tương thích.
- [InfluxDB OSS v2 — Use Grafana with InfluxDB OSS](https://docs.influxdata.com/influxdb/v2/tools/grafana/) — cấu hình datasource Flux/InfluxQL, token và v1 authorization.
- [InfluxDB OSS v2 — Use InfluxDB client libraries](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/) — các thư viện client hỗ trợ API v2.
- [InfluxDB OSS v2 — Go client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/go/) — cấu hình URL, token, organization, bucket và ghi dữ liệu bằng Go.
- [InfluxDB OSS v2 — Manage API tokens](https://docs.influxdata.com/influxdb/v2/security/tokens/) — loại token, quyền và token hashing từ phiên bản 2.9.
- [InfluxDB OSS v2 — `influx auth create`](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/) — tạo API token có quyền theo bucket.
- [InfluxDB OSS v2 — `influx v1 auth create`](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/auth/create/) — tạo authorization tương thích 1.x.
- [InfluxDB OSS v2 — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/get-started/query/) — khác biệt giữa Flux và InfluxQL trong 2.x.
- [InfluxDB OSS v2 — Tools and integrations](https://docs.influxdata.com/influxdb/v2/tools/) — Grafana, Chronograf và các tích hợp.
