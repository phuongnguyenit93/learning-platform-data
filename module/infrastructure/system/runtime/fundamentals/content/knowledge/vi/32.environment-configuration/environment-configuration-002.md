# Thứ tự ưu tiên giữa các nguồn cấu hình

## 1. Vì sao một giá trị cấu hình có thể xuất hiện ở nhiều nơi?

Một chương trình thường cần các giá trị như cổng lắng nghe, đường dẫn dữ liệu, địa chỉ dịch vụ phụ thuộc, giới hạn worker, mức log, timeout hoặc feature flag. Các giá trị này có thể đến từ nhiều nguồn:

- Giá trị mặc định được đóng gói cùng chương trình.
- File cấu hình trên máy hoặc trong image triển khai.
- File riêng cho môi trường development, staging hoặc production.
- Biến môi trường do process nhận khi khởi chạy.
- Tham số dòng lệnh do người vận hành truyền.
- Cấu hình từ control plane hoặc dịch vụ quản lý tập trung.
- Secret store cung cấp credential và key.
- Giá trị được tạo từ metadata của host, container hoặc nền tảng chạy.

Nếu cùng một key xuất hiện ở nhiều nguồn, runtime cần một quy tắc để quyết định giá trị nào có hiệu lực. Quy tắc đó được gọi là **thứ tự ưu tiên cấu hình (configuration precedence)**. Nếu không xác định rõ, hai máy chạy cùng binary có thể hoạt động khác nhau vì nhận nguồn cấu hình theo thứ tự khác nhau.

Bài học thuộc chương **Cấu hình môi trường** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là cách hợp nhất nhiều nguồn, giải quyết xung đột theo từng key, kiểm tra kết quả và giữ cấu hình nhất quán trong suốt vòng đời chương trình.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Configuration source** | Nơi cung cấp một hoặc nhiều giá trị cấu hình |
| **Precedence** | Quy tắc xác định nguồn nào thắng khi nhiều nguồn cùng đặt một key |
| **Overlay** | Lớp cấu hình bổ sung hoặc ghi đè lên lớp nền |
| **Merge** | Hợp nhất dữ liệu từ nhiều nguồn theo quy tắc đã định |
| **Default** | Giá trị dự phòng khi không có nguồn có ưu tiên cao hơn cung cấp key |
| **Environment variable** | Giá trị trong môi trường process, thường được truyền từ parent process hoặc hệ thống triển khai |
| **Profile** | Tập cấu hình dành cho một môi trường hoặc mục đích chạy |
| **Provenance** | Thông tin cho biết giá trị hiệu lực đến từ nguồn nào |
| **Reload** | Đọc và áp dụng lại cấu hình trong lúc process đang chạy |
| **Configuration snapshot** | Một phiên bản cấu hình nhất quán được dùng tại một thời điểm |

## 2. Precedence và merge là hai quyết định khác nhau

### 2.1. Precedence: key nào thắng?

Giả sử `request_timeout` xuất hiện trong file cấu hình, environment variable và command line. Nếu policy quy định command line có ưu tiên cao nhất, giá trị từ command line được chọn.

~~~text
defaults:
    request_timeout = 10s

config file:
    request_timeout = 15s

environment:
    REQUEST_TIMEOUT = 20s

command line:
    --request-timeout=5s

effective:
    request_timeout = 5s
~~~

Đây là ví dụ về một thứ tự phổ biến, không phải quy tắc bắt buộc cho mọi ứng dụng. Mỗi hệ thống phải công bố precedence thực tế của nó.

### 2.2. Merge: các cấu trúc được kết hợp thế nào?

Precedence trả lời nguồn nào thắng khi cùng một key có nhiều giá trị. Merge trả lời cách kết hợp các cấu trúc như map, list hoặc object lồng nhau.

Ví dụ:

~~~text
File A:
    server:
        port = 8080
        host = "0.0.0.0"

File B:
    server:
        port = 9090

Merged:
    server:
        port = 9090
        host = "0.0.0.0"
~~~

Ở đây, map được merge theo từng key: `port` bị ghi đè, còn `host` được giữ từ file A. Một hệ thống khác có thể thay toàn bộ object `server` khi file B định nghĩa object này. Cả hai đều có thể hợp lệ nếu được tài liệu hóa rõ.

### 2.3. Không được mặc định mọi nguồn đều merge đệ quy

Một file có thể được merge từng key, nhưng list có thể được thay thế toàn bộ; một object có thể được merge nông; một số nguồn có thể được xem là một document hoàn chỉnh. Nếu không định nghĩa, kết quả dễ gây bất ngờ.

## 3. Một thứ tự ưu tiên cấu hình thường gặp

Một ứng dụng có thể chọn thứ tự từ thấp tới cao như sau:

~~~text
1. Built-in defaults
2. Packaged/base configuration
3. Host or system configuration
4. Application configuration
5. Environment-specific profile
6. Environment variables
7. Command-line arguments
8. Explicit runtime override / control-plane override
~~~

Thứ tự này chỉ là ví dụ để minh họa. Không phải mọi hệ thống đều có đủ các nguồn, và một số hệ thống đặt remote config, command line hoặc secret store ở vị trí khác.

### 3.1. Vì sao defaults thường có ưu tiên thấp?

Default giúp chương trình có thể chạy với cấu hình tối thiểu. Người triển khai có thể thay đổi giá trị mà không phải sửa binary. Nếu default có ưu tiên cao hơn cấu hình triển khai, các giá trị tùy chỉnh sẽ không có tác dụng.

### 3.2. Vì sao command line thường có ưu tiên cao?

Tham số dòng lệnh thường được truyền có chủ đích cho một lần chạy, ví dụ đổi port hoặc bật chế độ chẩn đoán. Đặt nó ở ưu tiên cao giúp người vận hành override cấu hình nền trong một lần thực thi.

Tuy nhiên, một nền tảng có thể cố ý đặt policy quản trị tập trung cao hơn command line để người dùng không thể vượt qua giới hạn bảo mật. Precedence phải phản ánh quyền quyết định thực sự, không chỉ sự tiện lợi.

### 3.3. Ưu tiên phải được công bố như một phần contract

Tài liệu cấu hình nên nói rõ:

- Nguồn nào được hỗ trợ.
- Nguồn nào có ưu tiên cao hơn.
- Cấu hình có được merge hay thay thế.
- Quy tắc áp dụng theo từng key hay theo toàn bộ document.
- Cách xử lý key bị lặp trong cùng một nguồn.
- Cách biểu diễn giá trị unset, empty và null.

## 4. Các nguồn cấu hình và phạm vi của chúng

| Nguồn | Phạm vi thường gặp | Điểm cần chú ý |
|---|---|---|
| Built-in default | Mọi lần chạy của binary | Cần giá trị an toàn và hợp lý |
| Packaged config | Một bản phát hành/image | Có thể thay đổi theo package version |
| System config | Host hoặc node | Có thể ảnh hưởng nhiều ứng dụng |
| Application config file | Một ứng dụng/instance | Cần quyền truy cập và quản lý version |
| Profile config | Development/staging/production | Phải xác định profile được chọn từ đâu |
| Environment variables | Một process và process con được kế thừa | Có thể bị ảnh hưởng bởi parent process/container |
| Command line | Một lần khởi chạy | Có thể lộ secret trong process list hoặc shell history |
| Remote configuration | Một ứng dụng, nhóm instance hoặc tenant | Cần xử lý version, cache, outage và reload |
| Secret manager | Credential/key/token | Cần policy truy cập và rotation riêng |
| Runtime API override | Một process hoặc component | Cần quy định thời điểm, concurrency và lifetime |

Một nguồn có thể chứa cả giá trị cấu hình thông thường lẫn secret. Dù cùng tham gia quá trình resolve, hai loại dữ liệu nên có policy lưu trữ, truy cập, log và audit khác nhau.

## 5. Cấu hình mặc định và cấu hình đóng gói

### 5.1. Built-in default

Default là giá trị được dùng khi không có nguồn có ưu tiên cao hơn cung cấp key. Default nên:

- Cho phép chạy an toàn trong tình huống phổ biến.
- Không chứa credential hoặc secret.
- Có giới hạn tài nguyên hợp lý.
- Có đơn vị và semantics rõ ràng.
- Không phụ thuộc ngầm vào máy phát triển của tác giả.

Ví dụ, timeout mặc định có thể là 5 giây thay vì vô hạn. Tuy nhiên, giá trị đúng phụ thuộc workload và cần được chọn có chủ đích.

### 5.2. Packaged/base configuration

Package hoặc container image có thể chứa file cấu hình nền. File này xác định giá trị mặc định dành cho một bản build, nhưng không nên chứa thông tin riêng của một deployment như password production hoặc địa chỉ nội bộ thay đổi theo môi trường.

### 5.3. Default không phải policy bắt buộc

Nếu một giá trị là giới hạn bảo mật bắt buộc, không nên chỉ đặt nó trong default có thể bị override bởi mọi nguồn khác. Cần phân biệt:

- **Default:** có thể được thay thế.
- **Policy/constraint:** điều kiện phải luôn được tuân thủ.
- **Maximum/minimum bound:** giới hạn mà mọi giá trị cuối cùng phải thỏa mãn.

Ví dụ, người vận hành có thể tăng worker count nhưng không được vượt maximum do platform áp đặt. Đây là validation constraint, không chỉ là precedence.

## 6. File cấu hình và profile theo môi trường

### 6.1. Base file và overlay

Một ứng dụng có thể dùng file nền cùng file overlay:

~~~text
config/
    base.yaml
    development.yaml
    staging.yaml
    production.yaml
~~~

Runtime đọc base trước, sau đó đọc profile được chọn và merge theo policy. Profile chỉ nên chứa khác biệt so với base để tránh sao chép toàn bộ cấu hình.

### 6.2. Profile selection cũng là cấu hình

Giá trị chọn profile, ví dụ `APP_ENV=production`, tự nó cần có nguồn và precedence rõ ràng. Nếu file profile chọn staging nhưng command line chọn production, runtime phải biết nguồn nào quyết định profile trước khi tải overlay tương ứng.

### 6.3. Không nên tự đoán môi trường từ hostname

Hostname, IP hoặc đường dẫn có thể hữu ích làm metadata, nhưng tự suy luận production/development từ tên máy dễ tạo hành vi bất ngờ. Tốt hơn là profile được khai báo rõ qua deployment metadata, environment variable hoặc tham số có kiểm soát.

### 6.4. Profile không phải cơ chế bảo mật

Đặt `profile=production` không tự bảo đảm secret production được bảo vệ hoặc debug endpoint bị tắt. Các policy bảo mật cần được xác thực độc lập và không được phụ thuộc vào một nhãn môi trường dễ bị giả mạo.

## 7. Environment variables

Environment variable là cặp tên/giá trị được gắn với môi trường của process. Process thường nhận chúng từ parent process, service manager, container runtime, shell hoặc nền tảng triển khai.

### 7.1. Ưu điểm

- Không cần sửa file cấu hình trong image.
- Dễ truyền cấu hình khác nhau cho từng deployment.
- Phù hợp với container và process được khởi chạy tự động.
- Có thể dùng cho override đơn giản theo từng key.

### 7.2. Hạn chế

- Thường là chuỗi, cần parse và validate type.
- Tên key có thể bị đổi chữ hoa/thường hoặc mapping khác nhau theo platform.
- Có thể bị kế thừa ngoài ý muốn bởi child process.
- Có thể xuất hiện trong diagnostic dump, process inspection hoặc log.
- Khó biểu diễn cấu trúc lồng nhau và list phức tạp nếu không có convention.

### 7.3. Quy tắc đặt tên và mapping

Một ứng dụng có thể quy ước:

~~~text
server.port          -> APP_SERVER_PORT
server.read_timeout  -> APP_SERVER_READ_TIMEOUT
logging.level        -> APP_LOGGING_LEVEL
~~~

Mapping cần ổn định, tránh hai key khác nhau cùng biến thành một tên environment variable sau khi chuẩn hóa. Cần xác định delimiter, chữ hoa/thường, escaping và cách biểu diễn index/list.

### 7.4. Environment variable vắng mặt và chuỗi rỗng

Hai trạng thái này không nhất thiết giống nhau:

- Key không tồn tại: nguồn này không cung cấp giá trị.
- Key tồn tại với chuỗi rỗng: nguồn có cung cấp giá trị rỗng.

Nếu runtime coi empty là unset, người vận hành có thể không xóa được một giá trị có default khác. Nếu empty là giá trị hợp lệ, cần parse theo type và semantics của key.

## 8. Command-line arguments

Command line phù hợp với override có chủ đích cho một lần chạy:

~~~text
service --port 9000 --log-level debug --read-timeout 3s
~~~

### 8.1. Ưu tiên và khả năng truy vết

Nếu command line có ưu tiên cao, giá trị hiệu lực có thể khác file và environment. Runtime nên có cách hiển thị nguồn của giá trị để operator hiểu vì sao file vừa sửa không có tác dụng.

### 8.2. Secret không nên truyền tùy tiện qua command line

Argument có thể xuất hiện trong process listing, shell history, job metadata hoặc hệ thống giám sát. Với secret, nên dùng secret manager, file được bảo vệ hoặc cơ chế credential chuyên dụng; command line chỉ nên truyền reference/token ngắn hạn nếu policy cho phép.

### 8.3. Flag boolean và phủ định

Nếu có `--feature` và `--no-feature`, cần định nghĩa precedence khi cả hai cùng xuất hiện, cũng như hành vi khi flag không xuất hiện. “Không truyền flag” thường nên giữ giá trị từ nguồn thấp hơn, thay vì tự động đặt false.

### 8.4. Lặp lại cùng một argument

Với `--port 8000 --port 9000`, parser cần quy định:

- Giá trị cuối cùng thắng.
- Giá trị đầu tiên thắng.
- Báo lỗi do key bị lặp.
- Cho phép nhiều giá trị nếu key là list.

Không nên để kết quả phụ thuộc vào chi tiết parser không được tài liệu hóa.

## 9. Remote configuration và control plane

Remote configuration cho phép thay đổi cấu hình mà không cần phát hành lại binary hoặc sửa từng node. Nó thường được dùng cho feature flag, rollout, endpoint, quota hoặc policy.

### 9.1. Remote config có thể thay đổi khi process đang chạy

Không giống file hoặc environment thường được đọc lúc startup, remote config có thể được cập nhật liên tục. Runtime cần xác định:

- Cập nhật có áp dụng ngay hay ở lần reload tiếp theo?
- Giá trị được cache trong bao lâu?
- Khi service remote không truy cập được, dùng phiên bản cũ hay fail closed?
- Cách kiểm tra version và tính hợp lệ.
- Cách rollback về version trước.

### 9.2. Version và freshness

Mỗi bản cấu hình có thể mang version, revision hoặc timestamp. Process nên biết version đang áp dụng và có thể phát hiện update bị đảo thứ tự hoặc stale. Timestamp từ các máy không đồng bộ không phải lúc nào cũng đủ để xác định version mới hơn; revision monotonic hoặc version do control plane cấp thường rõ hơn.

### 9.3. Control plane và local override

Nếu operator có thể override remote config bằng local file hoặc command line, precedence phải được công bố. Một policy quản trị có thể được thiết kế không cho local override vượt qua. Đây là quyết định quyền kiểm soát, không chỉ là thứ tự tiện dụng.

### 9.4. Outage và fail-safe behavior

Khi remote config không khả dụng:

- Tiếp tục dùng snapshot gần nhất nếu còn an toàn.
- Dùng default an toàn nếu không có snapshot.
- Từ chối startup nếu thiếu cấu hình bắt buộc.
- Chuyển một feature sang chế độ fail-closed.

Hành vi đúng phụ thuộc loại key. Timeout thông thường có thể dùng cached value; policy truy cập nhạy cảm có thể yêu cầu fail-closed.

## 10. Secret store là nguồn cấu hình đặc biệt

Secret manager có thể cung cấp password, API key, certificate, private key hoặc token. Secret có thể được tham chiếu từ file/environment thay vì đặt trực tiếp trong cấu hình.

### 10.1. Không nên coi secret như một string thông thường

Secret cần:

- Quyền truy cập tối thiểu.
- Audit truy cập và rotation.
- Tránh xuất hiện trong log/config dump.
- Hạn chế copy vào environment hoặc command line nếu có lựa chọn an toàn hơn.
- Xóa/zero memory khi phù hợp với khả năng runtime và threat model.

### 10.2. Precedence không nên vô tình làm lộ secret

Nếu cùng một key secret xuất hiện trong file, environment và secret manager, cần xác định nguồn nào được tin cậy. Một environment variable có thể override secret manager trong cấu hình sai, khiến ứng dụng dùng credential cũ hoặc credential không được quản lý.

### 10.3. Reference và resolved secret

Config có thể chứa reference như `secret://service/database-password`; runtime resolve reference qua secret manager rồi giữ giá trị trong bộ nhớ theo policy. Khi diagnostic hiển thị provenance, chỉ nên hiển thị tên nguồn/reference đã redacted, không in resolved secret.

## 11. Resolve cấu hình theo từng key

Một thuật toán đơn giản là xét nguồn từ ưu tiên cao xuống thấp và lấy giá trị đầu tiên được định nghĩa:

~~~text
resolve(key, sources_high_to_low):
    for source in sources_high_to_low:
        if source explicitly defines key:
            return source.value
    return NOT_FOUND
~~~

Sau đó áp dụng default hoặc báo thiếu cấu hình bắt buộc.

### 11.1. Phân biệt “không được định nghĩa” với false/zero

Các giá trị sau đều có thể hợp lệ:

- `false`
- `0`
- `""`
- `[]`
- `null` nếu schema cho phép

Không nên dùng truthiness để quyết định key có tồn tại hay không. Ví dụ `worker.enabled=false` là một override có chủ ý, không phải lý do để lấy `true` từ nguồn thấp hơn.

### 11.2. Explicit unset hoặc tombstone

Một số hệ thống cần khả năng xóa giá trị đã được đặt ở nguồn thấp hơn. Có thể dùng tombstone hoặc explicit unset marker. Khi đó resolver phải phân biệt:

- Key không xuất hiện: tiếp tục tìm nguồn thấp hơn.
- Key được đặt giá trị: chọn/merge giá trị.
- Key bị unset rõ ràng: chặn giá trị thấp hơn hoặc quay về default theo contract.

Semantics của unset cần được định nghĩa; không nên suy ra từ empty string.

### 11.3. Required và optional keys

Một key optional có thể dùng default hoặc không tồn tại. Một key required phải được cung cấp sau khi resolve; nếu thiếu, startup/reload nên báo lỗi rõ ràng thay vì dùng giá trị ngầm không an toàn.

## 12. Merge map, list và scalar

Các kiểu dữ liệu khác nhau cần merge semantics rõ:

| Kiểu | Quy tắc có thể chọn | Ví dụ |
|---|---|---|
| Scalar | Giá trị từ nguồn ưu tiên cao thắng | `port=9000` |
| Map/object | Merge đệ quy theo key hoặc replace toàn object | `server.host`, `server.port` |
| List | Replace, append, prepend hoặc merge theo ID | Danh sách allowed origins |
| Set | Union, replace hoặc remove theo phần tử | Feature/capability set |
| Secret reference | Thay thế theo source được tin cậy | Credential reference |

### 12.1. List không tự có một quy tắc merge hiển nhiên

Nếu file nền có:

~~~text
allowed_hosts = ["a.example", "b.example"]
~~~

và overlay có:

~~~text
allowed_hosts = ["c.example"]
~~~

Kết quả có thể là chỉ `["c.example"]` (replace) hoặc cả ba host (append/union). Với security allowlist, append ngoài ý muốn có thể mở rộng quyền truy cập. Vì vậy replace thường dễ suy luận hơn nếu không có yêu cầu merge cụ thể.

### 12.2. Map merge có thể tạo cấu hình lai

Merge đệ quy giữ lại các field không xuất hiện trong overlay. Điều này tiện nhưng có thể giữ một field cũ mà operator tưởng đã bị thay toàn object. Với những object có ý nghĩa atomic như credential bundle hoặc TLS identity, có thể cần replace toàn bộ object.

### 12.3. Delete key trong merge

Một overlay có thể cần xóa key của base. Cần định nghĩa cú pháp delete/tombstone và cách nó tương tác với default. Không nên coi `null`, empty string hoặc thiếu field là delete nếu schema không quy định.

## 13. Kiểu dữ liệu, parse và validation sau khi merge

Environment variable và command line thường là text; file có thể có type; remote config có thể được deserialize từ schema. Trước khi chương trình dùng giá trị, cần chuẩn hóa và validate.

### 13.1. Parse theo schema

Ví dụ:

~~~text
APP_PORT="8080"              -> integer 8080
APP_ENABLED="false"          -> boolean false
APP_TIMEOUT="250ms"          -> duration 250 milliseconds
APP_ALLOWED_HOSTS="a,b,c"    -> list according to declared delimiter
~~~

Không nên đoán kiểu chỉ từ chuỗi. Duration cần đơn vị; số cần giới hạn range; boolean cần tập biểu diễn được chấp nhận; list cần quy tắc escaping nếu phần tử chứa delimiter.

### 13.2. Validation trên giá trị hiệu lực

Có thể validate từng nguồn khi parse, nhưng validation cuối cùng cần chạy sau merge vì ràng buộc thường liên quan nhiều key:

- `min_workers` không lớn hơn `max_workers`.
- TLS enabled thì certificate/key reference phải có.
- Timeout không âm và không vượt maximum policy.
- Pool capacity không vượt quota deployment.
- Hai endpoint không được trùng nếu contract cấm.

### 13.3. Reject, clamp hay fallback?

Khi giá trị ngoài range, hệ thống có thể:

- **Reject:** báo lỗi và không khởi động/không reload.
- **Clamp:** giới hạn về min/max nếu policy cho phép.
- **Fallback:** dùng giá trị default.

Với security policy hoặc cấu hình bắt buộc, reject thường rõ ràng hơn âm thầm clamp/fallback. Nếu dùng fallback, phải ghi nhận để operator biết giá trị nhập vào không được áp dụng.

### 13.4. Unknown keys

Unknown key có thể là typo hoặc config dành cho version khác. Một hệ thống có thể reject unknown keys trong strict mode, hoặc warning trong compatibility mode. Không nên âm thầm bỏ qua mọi key vì lỗi chính tả có thể khiến policy quan trọng không được áp dụng.

## 14. Thứ tự load và dependency giữa các cấu hình

Không phải mọi nguồn có thể được đọc ngay từ đầu. Ví dụ, muốn tải profile file cần biết profile nào được chọn; muốn truy cập remote config cần endpoint và credential bootstrap.

Một trình tự khái quát:

1. Đọc bootstrap inputs tối thiểu.
2. Xác định deployment/profile.
3. Nạp base và profile configuration.
4. Nạp environment/CLI overrides.
5. Resolve secret references.
6. Merge và parse toàn bộ cấu hình.
7. Validate schema và cross-field constraints.
8. Tạo configuration snapshot.
9. Khởi tạo subsystem từ snapshot.

### 14.1. Bootstrap configuration

Bootstrap config là nhóm giá trị cần có để tải phần cấu hình còn lại, ví dụ endpoint control plane, tenant ID hoặc credential reference. Nó cần ít key, có default/policy rõ và tránh vòng phụ thuộc.

### 14.2. Tránh vòng phụ thuộc

Không nên cần remote config để biết địa chỉ remote config, hoặc cần secret store để lấy credential mà secret store lại cần credential chưa thể bootstrap. Những giá trị bootstrap cần một nguồn tin cậy có sẵn.

### 14.3. Thứ tự nạp không phải thứ tự khởi tạo subsystem

Có thể resolve toàn bộ config trước, sau đó khởi tạo subsystem theo dependency graph. Không nên để từng subsystem tự đọc lại các nguồn theo thứ tự riêng vì dễ tạo ra hai giá trị hiệu lực khác nhau trong cùng process.

## 15. Configuration provenance: biết giá trị đến từ đâu

Khi operator hỏi “vì sao port đang là 9000?”, runtime nên có cách giải thích:

~~~text
key: server.port
effective_value: 9000
source: command-line
overrode:
    - defaults: 8080
    - config file: 8443
    - environment: 8500
~~~

Đây là provenance. Nó giúp:

- Chẩn đoán vì sao sửa file không có tác dụng.
- Phát hiện override ngoài dự kiến.
- Kiểm toán thay đổi.
- So sánh cấu hình giữa các instance.
- Xác định nguồn không còn được dùng.

### 15.1. Redaction

Provenance không được làm lộ secret. Có thể hiển thị source name, version, key reference hoặc trạng thái “set” nhưng che giá trị. Không dump toàn bộ environment hoặc command line nếu có thể chứa credential.

### 15.2. Effective configuration

Runtime có thể cung cấp một bản effective config đã resolve để chẩn đoán. Cần phân quyền endpoint/file này, redact secret và ghi rõ version/snapshot. Effective config không nên được dùng làm cách lưu secret plaintext lâu dài.

### 15.3. Config diff

Khi reload, diff giữa snapshot cũ và mới giúp biết key nào thay đổi, nguồn nào thay đổi và subsystem nào cần cập nhật. Diff nên bỏ qua hoặc redact secret values; chỉ hiển thị fingerprint/version khi phù hợp.

## 16. Startup snapshot và runtime reload

### 16.1. Startup snapshot

Một process có thể đọc tất cả nguồn một lần lúc startup, merge, validate rồi tạo immutable snapshot. Các subsystem dùng cùng snapshot để tránh việc mỗi thành phần nhìn thấy một tổ hợp giá trị khác nhau.

### 16.2. Reload khi đang chạy

Reload có thể được kích hoạt bởi:

- File watcher hoặc signal.
- Admin/API request.
- Remote config update.
- Secret rotation event.
- Scheduled refresh.

Không phải key nào cũng có thể reload an toàn. Port listen, memory layout hoặc số worker có thể cần restart/recreate subsystem; log level có thể áp dụng ngay.

### 16.3. Atomic configuration swap

Một quy trình an toàn:

1. Đọc tất cả nguồn mới vào buffer/snapshot tạm.
2. Parse và validate toàn bộ.
3. Kiểm tra policy và dependency.
4. Chuẩn bị resource/subsystem mới nếu cần.
5. Chuyển pointer/reference tới snapshot mới một cách đồng bộ.
6. Cho request mới dùng snapshot mới.
7. Chờ request cũ hoàn tất với snapshot cũ rồi reclaim.

Nếu validate thất bại, giữ snapshot cũ. Tránh áp dụng một nửa config mới rồi để process ở trạng thái lai.

### 16.4. Reload có thể cần rollback

Nếu một subsystem không thể áp dụng config mới sau khi các subsystem khác đã đổi, cần transaction-like orchestration hoặc rollback. Có thể chuẩn bị trước tài nguyên mới rồi commit chuyển đổi một lần, hoặc phân loại key chỉ reload được sau restart.

## 17. Precedence và concurrency giữa nhiều nguồn cập nhật

Nếu file watcher, remote config và admin API cùng cập nhật, resolver cần biết bản nào mới hơn và nguồn nào có quyền cao hơn.

### 17.1. Priority không phải timestamp

Nguồn ưu tiên cao hơn có thể chứa giá trị cũ hơn nhưng vẫn thắng theo policy. Nếu hệ thống muốn “giá trị cập nhật gần nhất thắng”, đó là một quy tắc khác và cần version/ordering đáng tin cậy.

### 17.2. Không dùng thời gian máy làm thứ tự duy nhất

Clock skew có thể khiến timestamp của hai nguồn không so sánh được chính xác. Dùng revision, sequence hoặc server-assigned version khi cần ordering rõ.

### 17.3. Concurrent update

Nếu hai update cùng sửa một key, có thể dùng optimistic concurrency/version check, lock, compare-and-swap hoặc transaction ở control plane. Cần xác định update bị conflict sẽ retry, reject hay merge.

## 18. Configuration drift giữa các instance

Hai instance cùng version binary có thể có effective config khác nhau do:

- Environment variables khác.
- File mount hoặc profile khác.
- Secret version khác.
- Remote config propagation chưa đồng đều.
- Command line hoặc startup arguments khác.
- Reload thành công ở instance này nhưng thất bại ở instance kia.

### 18.1. So sánh cấu hình an toàn

Có thể so sánh:

- Config schema/version.
- Effective non-secret values.
- Source provenance.
- Remote revision.
- Secret version/fingerprint không tiết lộ secret.
- Timestamp/revision reload và trạng thái apply.

### 18.2. Drift không phải lúc nào cũng sai

Một nhóm instance có thể được cấu hình khác có chủ đích, ví dụ canary, region hoặc tenant. Cần phân biệt intended variation với drift ngoài dự kiến. Label deployment/role giúp so sánh đúng nhóm.

### 18.3. Reconciliation

Control plane có thể định kỳ so sánh desired configuration với observed configuration và đưa instance về trạng thái mong muốn. Reconciliation cần tránh ghi đè local override được phép và cần báo trạng thái khi instance không thể áp dụng config.

## 19. Bảo mật và tính toàn vẹn của cấu hình

Cấu hình có thể quyết định network exposure, authentication, authorization, TLS, file path, plugin loading và resource limit. Vì vậy config là một phần của security boundary.

Nguyên tắc:

- Chỉ đọc file cấu hình từ path và owner được tin cậy.
- Kiểm tra permission và symlink/path behavior khi threat model yêu cầu.
- Không cho nguồn ưu tiên thấp ghi đè policy bảo mật bắt buộc.
- Redact secret trong log, error và provenance.
- Xác thực remote config và kiểm soát quyền publish.
- Audit ai thay đổi key nhạy cảm và version nào được áp dụng.
- Validate URL, path, command, plugin và certificate reference.
- Giới hạn kích thước/nesting của config để tránh resource exhaustion.
- Có policy rõ cho unknown key và deprecated key.

### 19.1. Precedence không thay thế authorization

Nếu một user không có quyền đổi policy, chỉ đặt policy ở nguồn ưu tiên cao là chưa đủ. Cần kiểm tra quyền ai được phép ghi nguồn đó và runtime có xác thực integrity/signature của config hay không.

### 19.2. Configuration injection

Nếu một nguồn không tin cậy có thể đặt command, path hoặc module name, runtime có thể bị dẫn tới thực thi code hoặc truy cập tài nguyên ngoài ý muốn. Cần schema allowlist, validation và hạn chế capability.

## 20. Ví dụ: resolve cấu hình cho một service

Giả sử service có các key:

~~~text
server.port
server.host
database.pool_size
database.connect_timeout
logging.level
feature.new_checkout
~~~

Giá trị đến từ defaults, file base, file production, environment và CLI. Policy của ví dụ đặt ưu tiên từ thấp tới cao:

~~~text
defaults < base file < production file < environment < command line
~~~

Đầu vào:

~~~text
defaults:
    server.port = 8080
    database.pool_size = 10
    logging.level = "info"

production file:
    server.port = 8443
    database.pool_size = 30
    feature.new_checkout = false

environment:
    SERVER_PORT = "9000"
    DATABASE_POOL_SIZE = "40"

command line:
    --logging-level=debug
~~~

Effective configuration:

~~~text
server.port = 9000                 # environment wins
server.host = default or base      # no higher source defines it
database.pool_size = 40            # environment wins
database.connect_timeout = default/base
logging.level = "debug"            # command line wins
feature.new_checkout = false       # production file supplies it
~~~

Sau resolve, runtime phải parse `SERVER_PORT` và `DATABASE_POOL_SIZE` từ chuỗi sang integer, kiểm tra range và xác nhận pool size không vượt database/service quota. Nếu validation thất bại, không nên khởi động service với giá trị một phần.

## 21. Ví dụ: list allowlist và quy tắc merge

File nền:

~~~text
allowed_origins:
    - https://app.example
    - https://admin.example
~~~

Overlay production:

~~~text
allowed_origins:
    - https://portal.example
~~~

Nếu list dùng replace, kết quả chỉ có `https://portal.example`. Nếu dùng append, cả ba origin đều được cho phép. Với allowlist, append có thể vô tình mở rộng quyền; vì vậy phải xác định semantics theo ý nghĩa key, không chọn merge behavior chỉ vì tiện triển khai.

Một schema có thể quy định một số list là replace và một số list là set union, hoặc dùng explicit operation `add/remove`. Điều quan trọng là operator có thể dự đoán kết quả.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Environment variable luôn có ưu tiên cao nhất.” | Precedence do ứng dụng/platform quy định; command line hoặc policy có thể cao hơn. |
| “Nguồn ưu tiên cao nhất thay toàn bộ config.” | Có thể chỉ override key được định nghĩa; các key khác lấy từ nguồn thấp hơn. |
| “Precedence và merge là một.” | Precedence chọn giá trị khi xung đột; merge kết hợp map/list/object. |
| “Key không có và key rỗng là một.” | Absent và explicit empty có semantics khác nhau. |
| “False hoặc 0 nghĩa là chưa cấu hình.” | Đây có thể là giá trị override hợp lệ; cần kiểm tra key presence. |
| “List từ overlay luôn được nối vào list cũ.” | List có thể replace, append, union hoặc merge theo ID tùy schema. |
| “Default là giới hạn bắt buộc.” | Default có thể bị override; hard constraint cần validation/policy riêng. |
| “Profile production tự bảo đảm bảo mật.” | Profile chỉ là nhãn/cấu hình; authorization và security policy phải được kiểm tra riêng. |
| “Command line là nơi an toàn để truyền secret.” | Argument có thể xuất hiện trong process inspection hoặc history. |
| “Remote config outage luôn phải dừng process.” | Có thể dùng last-known-good hoặc fail-closed tùy loại key. |
| “Sửa file đồng nghĩa process đang chạy dùng giá trị mới.” | Cần reload/restart theo contract; startup snapshot có thể vẫn được giữ. |
| “Reload từng key một luôn an toàn.” | Có thể tạo tổ hợp cấu hình không nhất quán; nên validate và swap snapshot nguyên tử. |
| “Timestamp quyết định nguồn config nào mới hơn.” | Priority, revision và timestamp là các khái niệm khác nhau. |
| “Dump effective config giúp debug mà không có rủi ro.” | Secret và dữ liệu nhạy cảm phải được redact và kiểm soát truy cập. |
| “Cùng binary nghĩa các instance có cùng config.” | Environment, profile, secret version và remote revision có thể khác nhau. |

## 23. Cách tư duy về thứ tự ưu tiên cấu hình

~~~text
          CONFIGURATION SOURCES
      DEFAULT / FILE / ENV / CLI
       REMOTE / SECRET / RUNTIME
                  |
          SOURCE PRECEDENCE
                  |
           PER-KEY RESOLUTION
                  |
          MERGE BY DATA TYPE
         SCALAR / MAP / LIST
                  |
          PARSE + VALIDATE
                  |
       EFFECTIVE CONFIG SNAPSHOT
                  |
        START / RELOAD ATOMICALLY
                  |
        PROVENANCE / AUDIT / DRIFT
~~~

Thứ tự ưu tiên quyết định nguồn nào thắng khi nhiều nguồn đặt cùng một key; merge quyết định cách kết hợp những phần không xung đột hoặc cấu trúc lồng nhau. Sau khi resolve, runtime vẫn phải parse, validate ràng buộc và tạo một snapshot nhất quán trước khi các subsystem sử dụng.

Khi thiết kế cấu hình, hãy xác định **nguồn nào được phép cung cấp key, nguồn nào có quyền ghi đè, empty/null/unset khác nhau ra sao, map và list được merge thế nào, secret được resolve từ đâu, cấu hình có reload không và làm sao biết giá trị hiệu lực đến từ nguồn nào**. Precedence rõ ràng, validation ở cuối quá trình merge và provenance có kiểm soát giúp các instance vận hành dự đoán được trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
