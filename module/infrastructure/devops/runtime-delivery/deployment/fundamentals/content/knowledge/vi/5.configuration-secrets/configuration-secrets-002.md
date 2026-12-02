# Nguồn cấu hình: tệp, biến môi trường và dịch vụ cấu hình

Một ứng dụng thường chạy ở nhiều môi trường như development, staging và production. Mã nguồn có thể giống nhau, nhưng địa chỉ database, endpoint dịch vụ phụ thuộc, giới hạn tài nguyên, mức log và các lựa chọn vận hành sẽ khác nhau. Nếu những giá trị này bị gắn cứng vào mã hoặc artifact, mỗi môi trường dễ trở thành một bản ứng dụng riêng và việc phát hành trở nên khó kiểm soát.

Quản lý cấu hình là một phần quan trọng của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**. Đội triển khai cần xác định giá trị nào thuộc cấu hình, giá trị nào là bí mật, nguồn nào cung cấp từng giá trị và cách xác minh chúng trước khi mở traffic. Ba nguồn phổ biến là tệp cấu hình, biến môi trường và dịch vụ cấu hình tập trung. Mỗi nguồn có cách phân phối, cập nhật, bảo mật và vận hành khác nhau.

## 1. Cấu hình là gì và vì sao cần tách khỏi mã nguồn?

**Cấu hình (configuration)** là tập giá trị điều khiển cách một ứng dụng hoạt động trong một môi trường cụ thể mà không cần thay đổi mã nguồn. Ví dụ:

- Endpoint của database, cache, message broker hoặc dịch vụ bên ngoài.
- Cổng lắng nghe, timeout, retry, connection pool và giới hạn concurrency.
- Mức log, sampling rate và địa chỉ telemetry collector.
- Số lượng worker, giới hạn batch và thời gian chạy tác vụ.
- Feature flag, chế độ bảo trì và các lựa chọn hành vi có thể thay đổi theo môi trường.

Một ứng dụng có thể có cấu hình mặc định an toàn trong artifact, sau đó nhận giá trị riêng của môi trường lúc khởi động hoặc trong khi chạy. Cách làm này cho phép build artifact một lần và triển khai cùng artifact đó ở nhiều môi trường.

Cần phân biệt ba loại dữ liệu:

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| Mã và artifact | Logic xử lý đơn hàng, binary, container image | Version control, build và phát hành |
| Cấu hình thông thường | Timeout, endpoint, log level, feature flag | Tệp, biến môi trường hoặc config service |
| Bí mật (secret) | Mật khẩu, API token, private key, credential | Secret manager hoặc cơ chế phân phối bí mật có kiểm soát |

Một giá trị có thể là cấu hình ở góc độ kỹ thuật nhưng vẫn là bí mật về bảo mật. Ví dụ, URL database có thể là cấu hình, trong khi username/password hoặc token trong connection string là secret. Không nên xem mọi thứ trong tệp cấu hình là dữ liệu công khai.

### Mục tiêu của quản lý cấu hình

Một hệ thống quản lý cấu hình tốt cần đáp ứng:

1. **Tách biệt mã và môi trường:** thay endpoint hoặc timeout không buộc phải build lại artifact.
2. **Có nguồn chuẩn:** biết giá trị hiện tại đến từ đâu và ai được phép thay đổi.
3. **Có thể kiểm tra:** xác thực kiểu dữ liệu, miền giá trị và quan hệ giữa các trường trước khi ứng dụng phục vụ.
4. **Có lịch sử:** biết thay đổi nào đã xảy ra, do ai, khi nào và vì sao.
5. **Phân phối an toàn:** giới hạn quyền đọc, tránh lộ secret qua log, repository hoặc hệ thống chẩn đoán.
6. **Có khả năng phục hồi:** nếu nguồn cấu hình tạm thời không truy cập được, ứng dụng có hành vi được dự tính trước.
7. **Có thể rollback:** khôi phục phiên bản cấu hình tương thích khi thay đổi gây lỗi.

## 2. Nguồn thứ nhất: tệp cấu hình

Tệp cấu hình lưu các giá trị ở dạng văn bản có cấu trúc hoặc định dạng đơn giản. Các định dạng thường gặp gồm YAML, JSON, TOML, INI và properties. Ứng dụng đọc tệp khi khởi động hoặc nạp lại khi có thay đổi.

Ví dụ, tệp YAML cho một dịch vụ đơn hàng:

~~~yaml
server:
  port: 8080
  request_timeout_ms: 2500

database:
  host: orders-db.internal
  port: 5432
  name: orders

logging:
  level: INFO

workers:
  concurrency: 8
  batch_size: 100
~~~

Tệp này chứa các tham số thông thường. Thông tin xác thực database được cấp qua một kênh secret riêng và không được ghi vào ví dụ hoặc commit vào repository.

### 2.1. Tệp mặc định và tệp theo môi trường

Ứng dụng có thể đóng gói một tệp mặc định với artifact, ví dụ:

- application-default.yaml: giá trị mặc định an toàn.
- application-staging.yaml: giá trị dành cho staging.
- application-production.yaml: giá trị dành cho production.

Một cách khác là giữ một cấu trúc cấu hình duy nhất, rồi mount tệp riêng của môi trường vào đường dẫn được ứng dụng đọc. Cách thứ hai giúp artifact không phải chứa mọi cấu hình môi trường, nhưng cần bảo đảm tệp đúng phiên bản được phân phối đến đúng workload.

Tệp mặc định chỉ nên chứa giá trị có thể dùng an toàn khi thiếu cấu hình. Không nên để mặc định trỏ đến production hoặc mở quyền truy cập rộng, vì một môi trường chưa được cấu hình đầy đủ có thể vô tình kết nối nhầm hệ thống thật.

### 2.2. Ưu điểm và giới hạn

**Ưu điểm:**

- Có cấu trúc rõ ràng, phù hợp với nhiều nhóm tham số lồng nhau.
- Dễ review bằng diff trong hệ thống quản lý phiên bản.
- Có thể lưu cùng manifest triển khai hoặc được mount từ ConfigMap/config volume.
- Dễ kiểm tra cú pháp và schema trước khi deploy.
- Có thể phân phối như một đơn vị có version và checksum.

**Giới hạn:**

- Thay tệp không đồng nghĩa ứng dụng tự nhận giá trị mới; ứng dụng phải hỗ trợ reload hoặc được restart.
- Một tệp lớn có thể khiến thay đổi nhỏ ảnh hưởng đến nhiều tham số không liên quan.
- Tệp được đóng gói trong image khiến cập nhật cấu hình thường kéo theo build/deploy artifact mới.
- Nếu nhiều replica đọc các tệp khác thời điểm, chúng có thể chạy với cấu hình khác nhau.
- Tệp chứa secret có thể bị lộ qua repository, image layer, backup hoặc quyền đọc trên filesystem nếu không kiểm soát.

### 2.3. Cách nạp tệp an toàn

Ứng dụng nên:

1. Đọc tệp từ một đường dẫn được xác định rõ.
2. Parse theo định dạng đã công bố.
3. Kiểm tra schema, kiểu dữ liệu và giá trị bắt buộc.
4. Kết hợp với cấu hình mặc định và các nguồn override theo thứ tự đã quy định.
5. Tạo một cấu hình hoàn chỉnh trong bộ nhớ.
6. Chỉ bắt đầu nhận request khi cấu hình hợp lệ.

Khi reload, nên đọc toàn bộ tệp mới, parse và validate vào một cấu trúc tạm. Chỉ hoán đổi cấu hình đang hoạt động sau khi mọi kiểm tra thành công. Nếu tệp mới sai cú pháp hoặc thiếu trường bắt buộc, tiếp tục dùng cấu hình hợp lệ trước đó và phát cảnh báo. Không cập nhật từng trường một cách dở dang khiến request đồng thời nhìn thấy một cấu hình nửa cũ, nửa mới.

Nếu hệ thống thay tệp bằng cách ghi đè trực tiếp, tiến trình đọc có thể bắt gặp tệp chưa ghi xong. Nên tạo tệp tạm, ghi hoàn chỉnh rồi thay thế nguyên tử theo khả năng của filesystem và nền tảng.

## 3. Nguồn thứ hai: biến môi trường

Biến môi trường (environment variable) là các cặp tên và giá trị được truyền vào tiến trình khi khởi chạy. Nhiều runtime và nền tảng triển khai hỗ trợ cách này để cấp cấu hình mà không cần thay đổi artifact.

Ví dụ:

~~~text
APP_PORT=8080
APP_LOG_LEVEL=INFO
APP_DATABASE_HOST=orders-db.internal
APP_DATABASE_PORT=5432
APP_WORKER_CONCURRENCY=8
~~~

Ứng dụng đọc các biến theo tên đã thống nhất, chuyển chuỗi thành kiểu dữ liệu phù hợp rồi validate. Cần quy ước tiền tố, chữ hoa/chữ thường và cách ánh xạ tên để tránh trùng với biến của hệ điều hành hoặc thư viện.

### 3.1. Ưu điểm

- Đơn giản để truyền qua container runtime, process supervisor và hệ thống CI/CD.
- Phù hợp với một số lượng vừa phải các tham số phẳng.
- Có thể thay giá trị theo môi trường mà không sửa image.
- Tương thích với nhiều ngôn ngữ và framework.
- Dễ kết hợp với secret injection nếu nền tảng có cơ chế bảo vệ phù hợp.

### 3.2. Giới hạn

- Mọi giá trị thường được biểu diễn dưới dạng chuỗi; ứng dụng phải parse và validate.
- Cấu trúc lồng nhau và danh sách phức tạp khó biểu diễn, dễ dẫn đến quy ước tên khó đọc.
- Biến môi trường của tiến trình thường được xác định lúc khởi chạy. Thay giá trị ở control plane không tự động cập nhật môi trường của tiến trình đang chạy.
- Giá trị có thể xuất hiện trong process inspection, crash dump, diagnostic bundle hoặc log nếu ứng dụng in toàn bộ environment.
- Nhiều biến rời rạc khiến việc quản lý version và review thay đổi khó hơn so với một tệp cấu hình có schema.

Không nên dùng biến môi trường như một kho lưu trữ dữ liệu lớn hoặc cấu hình có cấu trúc sâu. Khi số lượng tham số tăng, có thể dùng biến môi trường để chỉ đường dẫn tệp hoặc tham chiếu đến config service, còn cấu trúc chi tiết nằm trong nguồn phù hợp hơn.

### 3.3. Parse và validate

Ví dụ, biến APP_WORKER_CONCURRENCY có giá trị là chuỗi "8". Ứng dụng cần chuyển thành số nguyên và kiểm tra giá trị lớn hơn 0, đồng thời không vượt giới hạn được hỗ trợ.

Các lỗi thường gặp gồm:

- Biến bắt buộc không tồn tại.
- Chuỗi không chuyển được thành số hoặc boolean.
- Giá trị hợp lệ về kiểu nhưng nằm ngoài miền cho phép.
- Tên biến không khớp với quy ước của ứng dụng.
- Biến của môi trường này bị đưa nhầm sang môi trường khác.

Nên thất bại sớm khi cấu hình bắt buộc không hợp lệ. Một ứng dụng không nên khởi động với concurrency bằng 0 hoặc endpoint rỗng rồi chỉ phát hiện lỗi khi có request thật.

## 4. Nguồn thứ ba: dịch vụ cấu hình tập trung

Dịch vụ cấu hình (configuration service) lưu và phân phối cấu hình từ một điểm quản lý tập trung. Ứng dụng hoặc agent trên môi trường chạy truy cập dịch vụ này qua API, SDK, sidecar hoặc cơ chế đồng bộ.

Dịch vụ cấu hình thường hỗ trợ:

- Quản lý nhiều ứng dụng, môi trường, vùng và tenant.
- Lưu phiên bản cấu hình, lịch sử thay đổi và người thực hiện.
- Phân quyền đọc/ghi theo service identity hoặc nhóm quản trị.
- Phân phối cấu hình động và thông báo khi có thay đổi.
- Rollout cấu hình theo nhóm, tỷ lệ hoặc điều kiện.
- Audit, phê duyệt và rollback về phiên bản trước.

Một số hệ thống tập trung vào tham số vận hành; một số khác hỗ trợ feature flag, policy hoặc secret. Cần xác định rõ chức năng nào thuộc config service và chức năng nào phải dùng secret manager chuyên biệt.

### 4.1. Luồng truy cập điển hình

~~~mermaid
flowchart LR
    O[Operator hoặc pipeline] -->|Validate và publish| C[Configuration service]
    C -->|Versioned config| A[Ứng dụng hoặc config agent]
    A --> V[Validate và áp dụng]
    V --> R[Runtime behavior]
    R --> M[Metrics và logs]
    M --> O
~~~

Pipeline hoặc người có quyền cập nhật cấu hình lên dịch vụ. Mỗi bản cấu hình được validate và lưu version. Ứng dụng lấy phiên bản phù hợp với service và environment, kiểm tra rồi áp dụng. Telemetry cho biết phiên bản nào đang hoạt động và tác động của thay đổi.

### 4.2. Ưu điểm

- Một nơi quản lý cấu hình cho nhiều dịch vụ và môi trường.
- Có thể thay đổi tham số mà không cần build artifact mới.
- Hỗ trợ phân quyền, audit và phê duyệt tập trung.
- Dễ triển khai rollout có kiểm soát và quay lại phiên bản trước.
- Có thể cung cấp cấu hình theo tenant, vùng hoặc nhóm người dùng.

### 4.3. Chi phí và rủi ro

- Ứng dụng phụ thuộc vào mạng và độ sẵn sàng của dịch vụ cấu hình.
- Cần quản lý identity, quyền truy cập, chứng thư và mã hóa đường truyền.
- Một lỗi cấu hình trung tâm có thể ảnh hưởng nhiều dịch vụ cùng lúc.
- Thay đổi động có thể làm các replica áp dụng không đồng thời.
- Cần thiết kế cache, retry, timeout và hành vi khi dịch vụ cấu hình mất kết nối.
- Hệ thống quản trị tập trung có thể trở thành một điểm có quyền tác động rộng, nên phải giới hạn blast radius.

Không nên để ứng dụng gọi config service đồng bộ cho mọi request. Thông thường, ứng dụng nạp cấu hình lúc khởi động, giữ bản hợp lệ trong bộ nhớ và cập nhật theo polling, watch hoặc push notification. Request nghiệp vụ đọc bản cấu hình đã được áp dụng, không phải chờ truy vấn cấu hình từ xa.

### 4.4. Cache và hành vi khi config service không sẵn sàng

Cần xác định rõ các trường hợp:

- **Khởi động mới:** nếu chưa có cấu hình bắt buộc và config service không truy cập được, ứng dụng có thể không đủ điều kiện Ready.
- **Đang vận hành:** nếu đã có bản cấu hình hợp lệ, ứng dụng có thể tiếp tục dùng bản đã cache trong thời gian mất kết nối.
- **Bản cập nhật mới không hợp lệ:** từ chối áp dụng, giữ bản trước và phát cảnh báo.
- **Bản cache quá cũ:** quyết định dựa trên mức độ quan trọng của tham số; có trường có thể tiếp tục dùng tạm, có trường phải dừng hoặc chuyển chế độ an toàn.
- **Khôi phục kết nối:** đồng bộ lại version, kiểm tra thứ tự và áp dụng thay đổi mới nhất một cách nhất quán.

Không có chính sách fallback chung cho mọi ứng dụng. Giá trị timeout cho một dashboard có thể chấp nhận cũ trong vài phút; policy kiểm soát thanh toán hoặc quyền truy cập có thể yêu cầu cập nhật nhanh và chặt chẽ hơn.

## 5. So sánh ba nguồn cấu hình

| Tiêu chí | Tệp cấu hình | Biến môi trường | Config service |
|---|---|---|---|
| Cấu trúc | Tốt cho cấu trúc lồng nhau | Chủ yếu là cặp tên/chuỗi | Tùy schema và API |
| Phân phối | Image, volume, mount hoặc file sync | Process/container runtime | API, SDK, agent hoặc sidecar |
| Thay đổi khi chạy | Cần reload hoặc restart | Thường cần restart tiến trình | Có thể hỗ trợ cập nhật động |
| Version và audit | Qua Git/artifact hoặc hệ thống lưu trữ | Phụ thuộc pipeline/orchestrator | Thường có sẵn nếu được thiết kế |
| Nhiều môi trường | Tệp riêng hoặc overlay | Giá trị khác theo môi trường | Namespace/context theo môi trường |
| Phụ thuộc mạng lúc runtime | Không bắt buộc sau khi file đã có | Không bắt buộc sau khi process khởi chạy | Thường có khi đồng bộ |
| Phù hợp | Cấu hình có cấu trúc, thay đổi theo release | Tham số phẳng, bootstrap và override | Cấu hình tập trung, thay đổi động, nhiều dịch vụ |
| Rủi ro chính | File sai, lệch version, quyền filesystem | Parse sai, lộ qua diagnostics, restart | Phụ thuộc dịch vụ trung tâm, blast radius |

Không có nguồn nào tốt nhất trong mọi trường hợp. Có thể kết hợp cả ba: tệp cung cấp cấu trúc mặc định, biến môi trường truyền tham số triển khai và config service quản lý các giá trị cần thay đổi tập trung trong lúc chạy.

## 6. Xác định thứ tự ưu tiên khi có nhiều nguồn

Khi một tham số xuất hiện ở nhiều nguồn, ứng dụng cần quy định nguồn nào có quyền quyết định. Nếu không, cùng một cấu hình có thể cho kết quả khác nhau giữa framework, môi trường chạy và cách khởi động.

Một thứ tự ví dụ:

1. Giá trị mặc định an toàn trong ứng dụng.
2. Tệp cấu hình được chọn cho môi trường.
3. Biến môi trường do hệ thống triển khai cấp.
4. Giá trị override từ config service cho các trường được phép thay đổi động.

Đây chỉ là một quy ước mẫu, không phải chuẩn bắt buộc. Tổ chức có thể chọn thứ tự khác, nhưng cần công bố và kiểm tra tự động. Một số trường nhạy cảm nên có nguồn duy nhất; ví dụ, secret không nên bị override tùy tiện bởi tệp mặc định hoặc biến môi trường không được bảo vệ.

Nên ghi nhận nguồn của từng giá trị mà không ghi chính giá trị nhạy cảm. Ví dụ, diagnostic có thể cho biết APP_DATABASE_HOST đến từ environment và APP_LOG_LEVEL đến từ file, nhưng không in credential hoặc token.

### Ví dụ hợp nhất cấu hình

Giả sử tệp mặc định khai báo:

~~~yaml
server:
  port: 8080
logging:
  level: INFO
workers:
  concurrency: 4
~~~

Môi trường production cung cấp APP_WORKERS_CONCURRENCY=8. Config service đặt logging.level=WARNING để giảm log trong một giai đoạn vận hành. Sau khi hợp nhất theo thứ tự đã định, ứng dụng có port 8080, concurrency 8 và log level WARNING.

Điều quan trọng là mỗi trường có quy tắc rõ ràng. Không nên để toàn bộ object từ config service ghi đè nguyên tệp nếu chỉ một trường được phép thay đổi, vì các trường khác có thể bị vô tình xóa hoặc quay về giá trị cũ.

## 7. Schema, kiểu dữ liệu và validation

Cấu hình cũng là dữ liệu đầu vào của ứng dụng. Nó cần được kiểm tra giống như request hoặc message.

Một schema có thể mô tả:

- Trường bắt buộc và tùy chọn.
- Kiểu dữ liệu: string, integer, boolean, duration, URL, danh sách hoặc object.
- Giá trị mặc định và miền hợp lệ.
- Quan hệ giữa các trường.
- Phiên bản schema và quy tắc tương thích.

Ví dụ, timeout phải lớn hơn 0; min replica không được lớn hơn max replica; nếu bật TLS thì phải có tham chiếu certificate phù hợp; nếu retry lớn hơn 0 thì cần giới hạn tổng thời gian retry để không vượt request deadline.

Có thể chia validation thành ba lớp:

1. **Cú pháp:** tệp parse được, biến có định dạng đúng.
2. **Schema và miền giá trị:** đúng kiểu, trường bắt buộc có mặt và giá trị nằm trong giới hạn.
3. **Ngữ nghĩa và dependency:** endpoint có thể phân giải, port phù hợp, feature flag không tạo tổ hợp xung đột và dependency đáp ứng điều kiện cần thiết.

Không phải mọi kiểm tra dependency đều nên chạy trong liveness probe. Một endpoint health check có thể báo readiness false khi ứng dụng thực sự chưa thể phục vụ; nhưng liveness không nên khiến tiến trình restart liên tục chỉ vì một dịch vụ ngoài đang gặp sự cố.

## 8. Quản lý cấu hình theo môi trường và theo vòng đời release

Cấu hình cần đi cùng quy trình phát hành. Mỗi release nên biết mình đang sử dụng phiên bản cấu hình nào để có thể giải thích hành vi và khôi phục khi cần.

Một mô hình quản lý thường gồm:

- **Base config:** giá trị mặc định dùng chung, không chứa secret.
- **Environment overlay:** giá trị riêng cho development, staging hoặc production.
- **Deployment override:** tham số do pipeline hoặc orchestrator cấp cho lần triển khai.
- **Dynamic config:** tập con được phép thay đổi khi ứng dụng đang chạy.
- **Secret reference:** tham chiếu đến secret được cấp qua hệ thống chuyên dụng.

Nên tránh sao chép toàn bộ tệp cấu hình giữa các môi trường rồi chỉnh thủ công. Cách đó dễ khiến staging và production lệch cấu trúc hoặc thiếu trường mới. Hãy giữ schema chung và chỉ override các giá trị thực sự khác nhau.

### Gắn cấu hình với release

Có thể ghi nhận các metadata sau trong release record:

- Artifact digest và release ID.
- Config version hoặc revision.
- Environment và region.
- Thời điểm áp dụng.
- Kết quả validation.
- Người hoặc pipeline thực hiện thay đổi.
- Kết quả smoke test và metric sau áp dụng.

Nhờ vậy, khi error rate tăng sau deploy, đội vận hành có thể xác định đó là thay đổi mã, thay đổi cấu hình hay cả hai.

### Tránh configuration drift

Configuration drift là chênh lệch giữa cấu hình chuẩn được khai báo và giá trị đang hoạt động. Drift có thể do chỉnh tay, một pipeline khác, một config service hoặc thao tác khẩn cấp.

Cần có cách phát hiện drift, xác định nguồn chuẩn và quy trình reconcile. Không tự động ghi đè mọi thay đổi thực tế mà chưa xem diff; một thay đổi khẩn cấp có thể đang giúp hệ thống phục hồi. Sau khi xử lý sự cố, cập nhật nguồn chuẩn để lần triển khai tiếp theo không xóa mất thay đổi đã được chấp nhận.

## 9. Cập nhật cấu hình an toàn khi dịch vụ đang chạy

Một thay đổi cấu hình có thể ảnh hưởng đến toàn bộ replica cùng lúc. Ví dụ, giảm timeout quá mạnh có thể làm tăng lỗi; tăng concurrency có thể khiến database quá tải; bật feature flag cho tất cả người dùng có thể mở một luồng chưa được kiểm chứng.

Quy trình cập nhật nên gồm:

1. Xác định trường được thay đổi, owner và lý do.
2. Validate schema, miền giá trị và quan hệ giữa các trường.
3. Đánh giá dependency, blast radius và cách rollback.
4. Áp dụng cho môi trường thử nghiệm hoặc một nhóm nhỏ nếu có thể.
5. Theo dõi metric, log, trace và chỉ số nghiệp vụ.
6. Tăng phạm vi theo từng bước.
7. Xác nhận các replica đang chạy phiên bản cấu hình mong muốn.
8. Lưu audit record và kết quả sau thay đổi.

### Reload động và restart

Không phải mọi tham số đều có thể reload an toàn.

| Nhóm tham số | Cách cập nhật thường phù hợp | Lưu ý |
|---|---|---|
| Log level | Có thể reload động | Cần kiểm soát tránh log quá nhiều |
| Feature flag | Có thể cập nhật động | Rollout theo nhóm và có kill switch |
| Timeout/retry | Có thể reload nếu client hỗ trợ | Kiểm tra tổng deadline và tải dependency |
| Connection pool | Có thể cần tái tạo pool | Tránh đóng connection đang phục vụ |
| Listen port | Thường cần restart hoặc thay endpoint | Phải phối hợp routing |
| Runtime heap/GC options | Thường cần restart | Giá trị gắn với lúc khởi chạy |
| TLS certificate | Có thể reload nếu server hỗ trợ | Xác minh chain, expiry và key pair |

Khi cần restart, dùng chiến lược rollout phù hợp để tránh toàn bộ replica cùng ngừng phục vụ. Khi reload động, ứng dụng vẫn cần validate và áp dụng nguyên tử để mọi request nhìn thấy một phiên bản cấu hình nhất quán.

## 10. Cấu hình và bí mật: ranh giới bảo mật

Secret không nên được xem như một trường cấu hình bình thường. Mật khẩu, token, private key, certificate private key và credential cần có vòng đời, quyền truy cập và quy trình luân chuyển riêng.

Các nguyên tắc quan trọng:

- Không commit secret vào Git, tệp cấu hình mặc định hoặc image.
- Dùng secret manager hoặc cơ chế phân phối secret của nền tảng.
- Ưu tiên workload identity để ứng dụng lấy quyền truy cập mà không cần lưu credential dài hạn.
- Chỉ cấp quyền đọc secret cần thiết cho đúng workload.
- Mã hóa khi truyền và khi lưu trữ theo năng lực của hệ thống.
- Không in secret vào log, exception, trace, metric label hoặc diagnostic dump.
- Luân chuyển credential có kế hoạch để phiên bản cũ và mới có thể cùng hoạt động trong khoảng chuyển tiếp.
- Thu hồi secret và quyền khi workload hoặc dịch vụ không còn sử dụng.

Biến môi trường có thể được dùng để truyền secret trong một số môi trường, nhưng cần hiểu rủi ro của process inspection, crash dump và công cụ debug. Nếu nền tảng hỗ trợ mount secret dưới dạng file với quyền filesystem hạn chế hoặc SDK lấy secret trực tiếp từ secret manager, hãy đánh giá các cách đó theo mô hình đe dọa của hệ thống.

Tệp cấu hình có thể chứa tham chiếu secret thay vì giá trị secret. Ví dụ:

~~~yaml
database:
  host: orders-db.internal
  credential_ref: secret://production/orders-db
~~~

Chuỗi tham chiếu trên chỉ minh họa ý tưởng; cú pháp thực tế phụ thuộc secret manager. Ứng dụng hoặc agent dùng workload identity để lấy credential, và chỉ giữ giá trị trong bộ nhớ hoặc nơi lưu trữ tạm được bảo vệ phù hợp.

## 11. Ví dụ thực tế: cấu hình dịch vụ orders-api

Giả sử orders-api chạy trong development, staging và production. Mã nguồn và image giống nhau; các giá trị môi trường được cấp riêng.

**Tệp cấu hình mặc định** chứa port, log level mặc định, timeout và cấu trúc worker. Tệp không chứa địa chỉ production hoặc credential.

~~~yaml
server:
  port: 8080
  request_timeout_ms: 2500

logging:
  level: INFO

database:
  port: 5432
  name: orders

workers:
  concurrency: 4
  batch_size: 100
~~~

**Biến môi trường** cung cấp giá trị triển khai như host database, log level hoặc concurrency. Pipeline chọn environment và cấp đúng giá trị từ kho cấu hình đã kiểm soát.

~~~text
APP_DATABASE_HOST=orders-db.production.internal
APP_LOG_LEVEL=WARNING
APP_WORKERS_CONCURRENCY=8
~~~

**Secret manager** giữ credential database. Workload nhận quyền đọc đúng secret thông qua identity được nền tảng cấp. Giá trị credential không nằm trong file mẫu hoặc biến cấu hình thông thường.

**Config service** quản lý một feature flag có thể thay đổi khi chạy, ví dụ bật luồng xử lý đơn hàng mới cho một nhóm tenant. Ứng dụng nạp config version, validate, áp dụng và gắn version đó vào telemetry.

Khi triển khai, ứng dụng nạp cấu hình mặc định, overlay của môi trường, biến môi trường và dynamic config theo thứ tự đã định. Sau khi validate, ứng dụng kết nối dependency và chuyển Ready. Nếu config service tạm thời mất kết nối, ứng dụng giữ bản dynamic config hợp lệ đã cache theo chính sách. Nếu khởi động mới mà thiếu cấu hình bắt buộc, ứng dụng không báo Ready và pipeline dừng rollout.

Khi cần thay timeout, nhóm cập nhật nguồn cấu hình chuẩn, validate trong staging, áp dụng cho một nhóm nhỏ replica rồi theo dõi p95 latency, error rate và database connection. Nếu số liệu xấu đi, nhóm rollback config version trước và xác nhận tất cả replica đã trở về cấu hình cũ.

## 12. Các lỗi thường gặp

- **Hard-code endpoint và tham số:** mỗi môi trường cần build một artifact riêng, dễ phát hành nhầm.
- **Dùng cấu hình mặc định không an toàn:** thiếu biến nhưng ứng dụng vẫn chạy với quyền hoặc endpoint không mong muốn.
- **Không validate kiểu và miền giá trị:** chuỗi sai định dạng chỉ gây lỗi khi request thật đến.
- **Có nhiều nguồn nhưng không có precedence:** cùng một tham số nhận giá trị khác nhau tùy cách khởi chạy.
- **Ghi secret trong tệp hoặc image:** secret tồn tại trong Git history, image layer hoặc bản backup.
- **In toàn bộ environment để debug:** token và credential có thể xuất hiện trong log hoặc crash report.
- **Kỳ vọng biến môi trường tự cập nhật:** tiến trình đang chạy vẫn giữ môi trường đã nhận lúc khởi động.
- **Reload từng trường riêng lẻ:** request đồng thời có thể đọc cấu hình không nhất quán.
- **Phụ thuộc config service trong mọi request:** một sự cố mạng biến dịch vụ cấu hình thành điểm lỗi trên đường xử lý nghiệp vụ.
- **Không có cache/fallback:** mất kết nối config service khiến mọi replica ngừng phục vụ dù vẫn có cấu hình hợp lệ.
- **Không gắn version cấu hình với release:** khó tìm nguyên nhân khi hành vi thay đổi sau phát hành.
- **Thay đổi cấu hình diện rộng ngay lập tức:** một giá trị sai có thể ảnh hưởng đồng thời nhiều dịch vụ hoặc tenant.

## 13. Checklist thiết kế và vận hành cấu hình

### Thiết kế

- [ ] Đã phân loại mã, cấu hình thông thường và secret.
- [ ] Mỗi tham số có tên, kiểu dữ liệu, đơn vị và miền hợp lệ.
- [ ] Có giá trị mặc định an toàn và quy tắc trường bắt buộc.
- [ ] Nguồn chuẩn và thứ tự ưu tiên được công bố.
- [ ] Cấu hình theo môi trường dùng chung schema.
- [ ] Artifact không chứa giá trị riêng của production.

### Bảo mật

- [ ] Secret được lưu và phân phối qua cơ chế chuyên dụng.
- [ ] Workload identity và quyền đọc được giới hạn tối thiểu.
- [ ] Secret không xuất hiện trong log, trace, image hoặc Git.
- [ ] Có kế hoạch rotation, overlap và revocation.
- [ ] Quyền truy cập và thay đổi cấu hình có audit.

### Triển khai và vận hành

- [ ] Pipeline validate cấu hình trước khi deploy.
- [ ] Ứng dụng chỉ Ready sau khi cấu hình bắt buộc hợp lệ.
- [ ] Có chính sách reload hoặc restart cho từng nhóm tham số.
- [ ] Reload áp dụng nguyên tử và giữ bản trước nếu validation thất bại.
- [ ] Config service có timeout, cache, retry và fallback phù hợp.
- [ ] Telemetry cho biết config version và release đang hoạt động.
- [ ] Có quy trình rollout, rollback và phát hiện configuration drift.
- [ ] Cấu hình cũ và secret không còn dùng được retire đúng cách.

## Kết luận

Tệp cấu hình phù hợp với dữ liệu có cấu trúc, dễ review và thường thay đổi cùng release; biến môi trường thuận tiện để truyền các tham số triển khai phẳng vào tiến trình; dịch vụ cấu hình tập trung hữu ích khi nhiều ứng dụng cần quản lý version, audit và cập nhật động. Ba nguồn có thể kết hợp, nhưng phải có schema, nguồn chuẩn, thứ tự ưu tiên và cách xử lý lỗi rõ ràng.

Cấu hình cần được validate trước khi ứng dụng phục vụ, được gắn với release để truy vết, được cập nhật theo từng bước có quan sát và có thể quay lại phiên bản hợp lệ. Secret cần được quản lý bằng cơ chế bảo mật riêng. Khi những nguyên tắc này được đưa vào CI/CD và nền tảng chạy, cùng một artifact có thể được triển khai nhất quán qua nhiều môi trường mà vẫn kiểm soát được hành vi và rủi ro.

