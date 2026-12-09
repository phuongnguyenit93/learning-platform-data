# Mặc định, ghi đè và thứ tự ưu tiên giữa các nguồn

Một ứng dụng thường nhận cấu hình từ nhiều nơi: giá trị mặc định trong mã, file cấu hình đi kèm, file riêng cho môi trường, biến môi trường, tham số dòng lệnh hoặc dịch vụ cấu hình từ xa. Mỗi nguồn có thể cung cấp một giá trị khác nhau cho cùng một thuộc tính. Nếu không có quy tắc rõ ràng, ứng dụng khó dự đoán giá trị cuối cùng và rất khó giải thích vì sao nó hoạt động theo cách đang thấy.

Trong cấu hình khai báo, người dùng mô tả giá trị mong muốn của các thuộc tính. Hệ thống kết hợp các nguồn, áp dụng thứ tự ưu tiên, kiểm tra kiểu và miền giá trị rồi tạo ra cấu hình hiệu lực (effective configuration). Giá trị mặc định giúp ứng dụng hoạt động khi người dùng không khai báo; override cho phép một nguồn có thẩm quyền cao hơn thay đổi giá trị từ nguồn thấp hơn.

Điều cần làm rõ là ba câu hỏi khác nhau: giá trị nào được dùng khi không có cấu hình, nguồn nào thắng khi có nhiều giá trị, và các cấu trúc phức hợp được kết hợp như thế nào. Thứ tự ưu tiên không tự quyết định cách merge map, list hay giá trị null.

## 1. Giá trị mặc định là điểm xuất phát

Giá trị mặc định (default) là giá trị hệ thống sử dụng khi không có nguồn cấu hình nào cung cấp giá trị cụ thể cho một thuộc tính. Ví dụ, dịch vụ thanh toán có thể dùng timeout mặc định 3 giây, số lần thử lại mặc định 2 và mức log mặc định là `INFO`.

```yaml
payment:
  timeout: 3s
  retry:
    maxAttempts: 2
    backoff: 500ms
logging:
  level: INFO
```

Các giá trị trên là ví dụ minh họa. Chúng có thể được đặt trong file mặc định, trong thư viện cấu hình hoặc trong mã khởi tạo. Vị trí lưu default không quan trọng bằng việc hợp đồng xác định rõ khi nào default được áp dụng.

Default giúp giảm số cấu hình người dùng phải viết và tạo hành vi nhất quán giữa các môi trường. Tuy nhiên, một default không phù hợp có thể gây rủi ro: timeout quá dài giữ tài nguyên, retry quá nhiều gây tải lên dịch vụ phụ thuộc, hoặc bật debug log làm lộ dữ liệu nhạy cảm.

Một default tốt cần có lý do, phạm vi và giá trị an toàn. Với thuộc tính bắt buộc như endpoint của hệ thống thanh toán hoặc khóa mã hóa, có thể không đặt default để buộc môi trường triển khai cung cấp giá trị.

## 2. Phân biệt default, giá trị được khai báo và override

Ba khái niệm thường bị dùng lẫn:

- **Default:** giá trị dự phòng khi không có nguồn nào khai báo thuộc tính.
- **Explicit value:** giá trị được người dùng hoặc một nguồn cấu hình chỉ định rõ.
- **Override:** giá trị ở nguồn có ưu tiên cao hơn thay thế hoặc điều chỉnh giá trị đến từ nguồn thấp hơn.

Ví dụ, file mặc định khai báo `payment.timeout: 3s`; file môi trường staging khai báo `payment.timeout: 5s`; biến môi trường triển khai khai báo `PAYMENT_TIMEOUT=8s`. Nếu thứ tự ưu tiên quy định biến môi trường cao hơn file, giá trị hiệu lực là 8 giây.

| Nguồn | Giá trị `payment.timeout` |
|---|---:|
| Default | 3 giây |
| File staging | 5 giây |
| Environment variable | 8 giây |
| Effective value | **8 giây** |

Giá trị 3 giây không bị xóa khỏi định nghĩa default; nó chỉ không được chọn trong cấu hình hiệu lực của lần chạy này. Nếu biến môi trường bị bỏ đi, hệ thống có thể quay lại 5 giây. Nếu file staging cũng không khai báo, nó quay lại 3 giây.

## 3. Thứ tự ưu tiên là một phần hợp đồng của hệ thống

Một ứng dụng có thể nhận cấu hình từ nhiều nguồn theo thứ tự ví dụ sau, từ thấp đến cao:

1. Default tích hợp trong ứng dụng.
2. File cấu hình chung được đóng gói cùng ứng dụng.
3. File cấu hình riêng theo môi trường, chẳng hạn `staging.yml`.
4. Biến môi trường của tiến trình.
5. Tham số dòng lệnh.
6. Giá trị được cấp bởi dịch vụ cấu hình từ xa có quyền ưu tiên cao nhất.

Đây chỉ là một thứ tự minh họa, không phải quy tắc chung của mọi framework. Một số framework đặt tham số dòng lệnh cao hơn biến môi trường; một số hệ thống dùng remote config ở vị trí khác; một số nguồn chỉ được phép quản lý một nhóm thuộc tính. Phải xem tài liệu của framework hoặc tự định nghĩa rõ thứ tự trong ứng dụng.

Giả sử thứ tự trong hệ thống của ta là:

```text
default < application.yml < profile.yml < environment < command line
```

Khi nhiều nguồn khai báo cùng một scalar property, giá trị từ nguồn cao hơn thắng. Nếu tham số dòng lệnh không cung cấp thuộc tính đó, hệ thống tiếp tục lấy giá trị từ nguồn thấp nhất còn khai báo.

Không nên suy luận thứ tự ưu tiên từ tên file, thứ tự alphabet hoặc thời điểm file được đọc. Thứ tự phải được định nghĩa và có thể quan sát được.

## 4. Ví dụ kết hợp nhiều nguồn cấu hình

Giả sử file cấu hình chung có nội dung:

```yaml
server:
  port: 8080
  shutdown: graceful

payment:
  timeout: 3s
  retry:
    maxAttempts: 2
    backoff: 500ms

feature:
  invoiceExport: false
  newCheckout: false
```

File `staging.yml` ghi đè một số giá trị:

```yaml
server:
  port: 8081

payment:
  timeout: 5s

feature:
  newCheckout: true
```

Môi trường triển khai lại đặt:

```text
PAYMENT_TIMEOUT=8s
FEATURE_INVOICE_EXPORT=true
```

Với giả định các map được merge theo key và nguồn có ưu tiên cao hơn chỉ ghi đè key mà nó cung cấp, cấu hình hiệu lực có thể là:

```yaml
server:
  port: 8081
  shutdown: graceful

payment:
  timeout: 8s
  retry:
    maxAttempts: 2
    backoff: 500ms

feature:
  invoiceExport: true
  newCheckout: true
```

Kết quả này dựa trên quy tắc merge đã giả định. Một thư viện khác có thể thay thế toàn bộ object `payment` khi một nguồn cung cấp object mới, khiến `retry` bị mất. Do đó, khi đọc một cấu hình nhiều lớp, cần biết cả thứ tự ưu tiên lẫn quy tắc merge cho từng loại dữ liệu.

## 5. Precedence và merge semantics là hai quyết định riêng

Precedence trả lời: nguồn nào có quyền cao hơn khi cùng cung cấp một thuộc tính? Merge semantics trả lời: khi hai nguồn cung cấp các cấu trúc có nhiều phần tử, chúng được kết hợp ra sao?

| Kiểu dữ liệu | Một quy tắc merge có thể dùng | Câu hỏi cần chốt |
|---|---|---|
| Scalar (`port`, `timeout`) | Nguồn cao hơn thay thế giá trị thấp hơn | Giá trị mới có thay toàn bộ giá trị cũ không? |
| Map/object | Merge đệ quy theo từng key | Key không được nhắc tới có được giữ không? |
| List/array | Thay toàn bộ list, nối thêm hoặc merge theo khóa | Phần tử trùng được xử lý thế nào? |
| Set | Hợp, giao hoặc thay thế | Có cần loại trùng và giữ thứ tự không? |
| Secret/reference | Thường thay reference hoặc chọn nguồn có thẩm quyền | Có được log giá trị thật không? |

Một hệ thống đơn giản có thể dùng quy tắc “nguồn cao hơn thay thế toàn bộ giá trị tại đường dẫn đó”. Một hệ thống khác merge map đệ quy nhưng thay list hoàn toàn. Cả hai đều có thể hợp lệ nếu được công bố rõ và áp dụng nhất quán.

## 6. Map thường được merge theo key, nhưng không phải lúc nào cũng vậy

Ví dụ nguồn thấp khai báo:

```yaml
database:
  host: db.internal
  port: 5432
  pool:
    min: 2
    max: 10
```

Nguồn cao chỉ khai báo:

```yaml
database:
  pool:
    max: 20
```

Với deep merge theo key, kết quả là:

```yaml
database:
  host: db.internal
  port: 5432
  pool:
    min: 2
    max: 20
```

Các key không xuất hiện trong nguồn cao được giữ lại. Nhưng nếu engine dùng shallow replacement cho object `database`, kết quả có thể chỉ còn `pool.max`, làm mất `host` và `port`. Cần xác nhận merge sâu hay thay thế object ở từng cấp.

Merge đệ quy cũng cần quy tắc khi hai phía khác kiểu. Ví dụ nguồn thấp cung cấp map `pool`, nguồn cao cung cấp scalar `pool: disabled`. Hệ thống nên từ chối xung đột kiểu hoặc quy định rõ giá trị mới thay toàn bộ map; không nên âm thầm tạo kết quả khó hiểu.

## 7. List và array cần quy tắc riêng

List là nguồn gây bất ngờ phổ biến vì nhiều chiến lược merge đều có vẻ hợp lý.

Nguồn thấp:

```yaml
security:
  allowedOrigins:
    - https://app.example
    - https://admin.example
```

Nguồn cao:

```yaml
security:
  allowedOrigins:
    - https://staging.example
```

Nếu list dùng replace, kết quả chỉ còn `https://staging.example`. Nếu dùng append, kết quả có cả ba origin. Nếu merge theo một khóa định danh, engine cần biết khóa nào nhận diện phần tử và cách xử lý phần tử trùng.

Với danh sách quyền truy cập, append có thể giữ lại một quyền cũ mà người vận hành nghĩ rằng đã loại bỏ. Với danh sách middleware, append có thể khiến một middleware chạy hai lần. Vì vậy, replace thường dễ dự đoán hơn cho list có ý nghĩa thứ tự; append chỉ nên dùng khi semantics được thiết kế rõ.

Không nên dùng một quy tắc merge list chung cho mọi thuộc tính. Có thể một trường cần thay toàn bộ, trường khác cần nối thêm, còn trường khác cần merge theo `name` hoặc `id`.

## 8. Missing, null, empty và default không đồng nghĩa

Một thuộc tính có thể ở nhiều trạng thái:

| Trạng thái | Ý nghĩa có thể có |
|---|---|
| Missing | Nguồn này không cung cấp thuộc tính |
| Explicit null | Nguồn chủ động đặt giá trị null hoặc yêu cầu xóa |
| Empty string | Có giá trị chuỗi nhưng độ dài bằng 0 |
| Empty list/map | Khai báo rõ collection/object rỗng |
| Defaulted | Hệ thống lấy giá trị dự phòng |
| Explicit value | Nguồn cung cấp một giá trị cụ thể |

Ví dụ:

```yaml
proxy:
  host: null
  bypassHosts: []
  username: ""
```

Tùy hợp đồng, `host: null` có thể xóa host được kế thừa, yêu cầu dùng auto-detection hoặc bị từ chối. `bypassHosts: []` thường diễn đạt rõ rằng không có host nào được bỏ qua. `username: ""` là chuỗi rỗng, khác với việc không khai báo `username`.

Khi merge, missing thường có nghĩa “nguồn này không can thiệp”; null có thể có nghĩa “xóa giá trị kế thừa”. Nhưng một số định dạng hoặc thư viện coi null giống missing. Cần xác định semantics trong parser, binder và API cập nhật. Đừng tự động thay null bằng default nếu việc đó làm mất ý định xóa hoặc vô hiệu hóa một giá trị được kế thừa.

## 9. Default có thể được áp dụng ở nhiều thời điểm

Default có thể xuất hiện ở các lớp khác nhau:

- **Code default:** giá trị khởi tạo trong class hoặc constructor.
- **Schema default:** giá trị mặc định được khai báo trong schema cấu hình.
- **Framework default:** giá trị do thư viện hoặc nền tảng tự cung cấp.
- **Deployment default:** giá trị do chart, manifest hoặc hệ thống triển khai đặt.
- **Environment default:** giá trị được script khởi chạy hoặc môi trường gán trước.

Nếu nhiều lớp cùng có default, cần biết lớp nào chạy trước và giá trị nào được xem là explicit. Ví dụ, constructor đặt `timeout = 3s`; binder đọc file không có trường timeout và để nguyên giá trị đó. Nhưng một framework khác có thể bind object mới với giá trị null rồi áp schema default sau đó.

Một cách thiết kế dễ kiểm soát là tạo một bước tổng hợp duy nhất:

1. Đọc các nguồn cấu hình theo thứ tự đã công bố.
2. Áp dụng merge semantics.
3. Áp default cho những trường vẫn chưa có giá trị.
4. Chuyển sang kiểu dữ liệu đích.
5. Kiểm tra schema và quy tắc nghiệp vụ.
6. Xuất effective configuration bất biến cho thành phần sử dụng.

Thứ tự này là một thiết kế minh họa. Một framework có thể áp default trong quá trình bind hoặc validation; khi dùng framework cụ thể, phải hiểu đúng vòng đời thực tế.

## 10. Biến môi trường và tham số dòng lệnh

Biến môi trường thuận tiện cho triển khai vì có thể thay đổi cấu hình mà không sửa file đóng gói. Một quy ước đặt tên thường chuyển đường dẫn thuộc tính thành chữ hoa và dùng dấu gạch dưới:

```text
payment.timeout       -> PAYMENT_TIMEOUT
payment.retry.maxAttempts -> PAYMENT_RETRY_MAX_ATTEMPTS
feature.newCheckout   -> FEATURE_NEW_CHECKOUT
```

Đây chỉ là quy ước ví dụ. Framework có thể dùng dấu gạch ngang, dấu chấm hoặc cách chuyển tên khác. Cần kiểm tra quy tắc binding chính thức để tránh hai tên môi trường cùng ánh xạ vào một thuộc tính.

Tham số dòng lệnh có thể dùng để override trong một lần chạy:

```text
app --payment.timeout=10s --feature.newCheckout=true
```

Không phải ứng dụng nào cũng cho phép CLI thắng environment variable. Hãy quy định precedence rõ ràng, nhất là khi cấu hình được tạo bởi hệ thống triển khai tự động.

Các giá trị từ environment và CLI thường là chuỗi ở đầu vào. Binder cần chuyển chúng thành kiểu đích như số nguyên, boolean, duration, enum hoặc URI. Nếu chuyển đổi thất bại, ứng dụng nên báo lỗi khởi động có tên thuộc tính và nguồn, thay vì dùng một giá trị mặc định không liên quan.

## 11. Profile và cấu hình theo môi trường

Profile cho phép chọn một nhóm cấu hình theo môi trường hoặc mục đích chạy. Ví dụ:

```yaml
# application.yml
logging:
  level: INFO
payment:
  endpoint: https://payments.example
  timeout: 3s
```

```yaml
# application-dev.yml
logging:
  level: DEBUG
payment:
  endpoint: http://localhost:9000
```

```yaml
# application-prod.yml
logging:
  level: WARN
payment:
  timeout: 5s
```

Nếu profile `prod` được kích hoạt và các file được merge theo key, cấu hình hiệu lực có thể giữ endpoint chung, lấy timeout 5 giây từ prod và mức log WARN. Tuy nhiên, cách nạp profile, thứ tự nhiều profile cùng hoạt động và quy tắc merge phụ thuộc framework.

Không nên dựa vào việc tên file `prod` tự động được nạp. Profile phải được kích hoạt theo cơ chế rõ ràng và được ghi nhận trong thông tin khởi động để vận hành có thể xác nhận ứng dụng đang dùng cấu hình nào.

## 12. Placeholder và tham chiếu giữa các thuộc tính

Một thuộc tính có thể tham chiếu giá trị từ thuộc tính khác:

```yaml
server:
  host: 0.0.0.0
  port: 8080
  baseUrl: "http://${server.host}:${server.port}"
```

Placeholder giúp tránh lặp lại cùng một giá trị. Nhưng hệ thống cần định nghĩa:

- Có cho phép tham chiếu thuộc tính ở nguồn khác không?
- Placeholder được resolve trước hay sau khi áp default và override?
- Tham chiếu vòng tròn được phát hiện thế nào?
- Thuộc tính không tồn tại sẽ báo lỗi hay dùng fallback?
- Giá trị sau resolve có được kiểm tra kiểu lại không?

Nếu `server.baseUrl` phụ thuộc `server.host` và `server.port`, việc resolve phải dùng giá trị hiệu lực sau khi các override cần thiết đã được áp dụng. Nếu resolve quá sớm, base URL có thể giữ port cũ dù nguồn cấu hình cao hơn đã thay port.

Một hệ thống tốt phát hiện vòng tham chiếu như `a -> b -> a` và báo đường dẫn chu trình, thay vì lặp vô hạn hoặc trả chuỗi chưa resolve.

## 13. Secret không nên được quản lý như cấu hình thông thường

Mật khẩu database, API token, private key và thông tin xác thực cần cơ chế bảo vệ riêng. Không nên đặt secret trực tiếp trong file cấu hình được commit vào source control.

Các lựa chọn thường gặp:

- Secret manager hoặc vault chuyên dụng.
- Secret được mount vào file với quyền truy cập giới hạn.
- Biến môi trường được cấp từ hệ thống triển khai có kiểm soát, nếu phù hợp với mô hình đe dọa.
- Reference đến secret theo tên và version thay vì nhúng giá trị thật vào spec.

Khi nhiều nguồn cùng cung cấp secret, precedence vẫn cần rõ nhưng log phải che giá trị. Công cụ chẩn đoán có thể hiển thị nguồn và version của secret, không hiển thị nội dung. Tránh in toàn bộ effective configuration nếu nó chứa thông tin xác thực.

Secret rotation cũng là một phần vòng đời cấu hình: ứng dụng có reload được không, cần restart không, phiên bản secret nào đang được dùng và cách rollback khi secret mới không hoạt động?

## 14. Provenance: biết giá trị hiệu lực đến từ đâu

Khi một thuộc tính có giá trị bất ngờ, chỉ nhìn effective value chưa đủ. Hệ thống nên lưu hoặc hiển thị provenance (nguồn gốc) của giá trị:

| Property | Effective value | Source |
|---|---|---|
| `server.port` | `8081` | `application-staging.yml` |
| `payment.timeout` | `8s` | `PAYMENT_TIMEOUT` |
| `payment.retry.maxAttempts` | `2` | `application.yml` |
| `feature.invoiceExport` | `true` | `FEATURE_INVOICE_EXPORT` |

Provenance giúp trả lời vì sao giá trị mặc định không được dùng, nguồn nào đang override và cần sửa ở đâu. Một công cụ debug cấu hình tốt nên hỗ trợ xem effective value, source, thứ tự ưu tiên và lịch sử thay đổi nếu hệ thống có lưu.

Khi merge map, provenance có thể cần theo từng leaf property thay vì chỉ theo object cha. Nếu `payment.timeout` đến từ environment còn `payment.retry.maxAttempts` đến từ file chung, chỉ ghi “payment đến từ environment” sẽ không đủ chính xác.

## 15. Validation sau khi tổng hợp cấu hình

Một cấu hình parse thành công chưa chắc hợp lệ. Ví dụ:

```yaml
payment:
  timeout: -2s
  retry:
    maxAttempts: 1000
```

YAML có thể parse bình thường, binder có thể chuyển `-2s` thành duration và `1000` thành integer, nhưng giá trị có thể vi phạm chính sách. Validation cần kiểm tra:

- Kiểu dữ liệu: số, boolean, enum, duration, URL.
- Miền giá trị: timeout dương, retry trong giới hạn.
- Trường bắt buộc: endpoint phải có khi bật tích hợp.
- Quan hệ giữa trường: `minPool <= maxPool`.
- Tính nhất quán giữa nguồn: không có hai nguồn độc quyền cùng ghi trường theo cách xung đột.
- Quyền: người hoặc workload chỉ được thay đổi nhóm thuộc tính được cấp phép.

Nên phân biệt lỗi parse, lỗi bind/type, lỗi validation và lỗi kết nối runtime. Một thông báo “configuration invalid” chung chung khiến việc vận hành khó khăn hơn nhiều.

## 16. Cấu hình bất biến và reload khi chạy

Một cách triển khai dễ dự đoán là tổng hợp cấu hình ở lúc khởi động, validation toàn bộ rồi cung cấp một snapshot bất biến cho các thành phần ứng dụng. Mọi thành phần đọc cùng một phiên bản cấu hình trong suốt vòng đời snapshot.

Một số ứng dụng cần thay đổi cấu hình mà không restart. Khi đó, hệ thống có thể tạo snapshot mới, kiểm tra hợp lệ rồi chuyển tham chiếu từ snapshot cũ sang snapshot mới. Cần quy định:

- Thành phần nào được reload nóng và thành phần nào cần restart.
- Việc cập nhật có nguyên tử không: các thành phần có thể thấy cấu hình nửa cũ nửa mới không?
- Nếu validation hoặc áp dụng thất bại, snapshot cũ có tiếp tục được dùng không?
- Các request đang chạy với snapshot cũ có được hoàn tất không?
- Có cần version hoặc event để các thành phần biết cấu hình đã đổi không?

Không nên cho từng thành phần tự đọc file và tự merge theo cách riêng; khi đó cùng một tiến trình có thể có nhiều cách hiểu về cấu hình hiệu lực.

## 17. Khi nhiều nguồn cấu hình xung đột

Xung đột có thể là hai giá trị khác nhau cho cùng một scalar, hai map có key mâu thuẫn hoặc hai nguồn cùng cố sở hữu một thuộc tính. Hệ thống cần chọn chính sách:

- **Override theo precedence:** nguồn cao hơn thắng.
- **Reject on conflict:** từ chối khi nhiều nguồn cùng khai báo thuộc tính độc quyền.
- **Merge theo schema:** kết hợp theo quy tắc riêng của từng kiểu.
- **Explicit ownership:** mỗi nguồn chỉ được phép quản lý một nhóm thuộc tính.

Không phải mọi cấu hình đều nên áp dụng “last write wins”. Với một số thuộc tính an toàn hoặc bảo mật, xung đột nên bị từ chối để tránh một nguồn ít đáng tin cậy override chính sách quan trọng. Ví dụ, file cấu hình của ứng dụng không nên có quyền hạ yêu cầu TLS do nền tảng bảo mật áp đặt.

Một hệ thống có thể chia cấu hình thành các namespace: nhóm do ứng dụng quản lý, nhóm do vận hành quản lý, nhóm do security policy quản lý. Precedence chỉ hoạt động trong phạm vi được phép; nó không nên cho phép nguồn có quyền thấp vượt qua một invariant bảo mật.

## 18. So sánh cấu hình nhiều nguồn với desired state

Cấu hình nhiều nguồn thường xác định giá trị ứng dụng sẽ sử dụng: timeout, endpoint, mức log, feature flag. Desired state thường mô tả trạng thái tài nguyên cần duy trì: số bản sao, phiên bản, mạng, quyền hoặc quan hệ phụ thuộc.

Hai khái niệm có thể kết hợp. Một controller có thể đọc cấu hình hiệu lực để biết chính sách triển khai, sau đó duy trì tài nguyên theo desired state. Nhưng cần tránh nhầm lẫn giữa “giá trị cấu hình được đọc” và “trạng thái hệ thống đã hội tụ”. Cấu hình `replicas: 3` được parse thành công không chứng minh đã có ba bản sao khỏe mạnh.

| Hình thức | Đầu ra chính | Vòng đời |
|---|---|---|
| Configuration resolution | Effective configuration đã merge và validate | Thường tại startup hoặc mỗi lần reload |
| SQL query | Tập dòng hoặc scalar kết quả | Một lần thực thi truy vấn |
| Java Stream | Kết quả pipeline trên nguồn dữ liệu | Khi terminal operation được gọi |
| Logic/constraint | Các phép gán hoặc nghiệm thỏa mô hình | Trong một lần suy luận/tìm kiếm |
| Desired state | Trạng thái tài nguyên cần duy trì | Reconcile lặp lại theo thời gian |

## 19. Kiểm thử precedence và merge semantics

Kiểm thử cấu hình cần xác nhận không chỉ giá trị mặc định mà cả tương tác giữa nguồn:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Không có nguồn override | Default được áp dụng đúng |
| Một nguồn override | Giá trị nguồn đó trở thành effective value |
| Nhiều nguồn cùng khai báo scalar | Nguồn có precedence cao hơn thắng hoặc conflict bị từ chối theo policy |
| Map ở nhiều nguồn | Key được merge hoặc thay thế đúng quy tắc |
| List ở nhiều nguồn | Replace/append/merge-by-key đúng hợp đồng |
| Missing và null | Không nhầm “không khai báo” với “xóa/đặt rỗng” |
| Placeholder | Resolve sau khi nguồn liên quan đã được hợp nhất |
| Sai kiểu hoặc sai miền | Startup/reload thất bại với thông báo chỉ rõ property và source |
| Secret | Giá trị không xuất hiện trong log hoặc diagnostic thông thường |
| Profile | Chỉ profile được kích hoạt mới được áp dụng |
| Reload | Snapshot mới được áp dụng nguyên tử hoặc rollback về snapshot cũ |
| Provenance | Có thể xác định nguồn của từng effective property |

Một bộ kiểm thử hữu ích tạo bảng dữ liệu gồm các nguồn và giá trị khác nhau, sau đó xác nhận effective configuration. Với cấu hình phức hợp, kiểm tra cả key được giữ lại, key bị thay, list trùng và xung đột kiểu. Cũng nên kiểm tra rằng thay đổi thứ tự nạp nguồn không làm kết quả khác đi nếu thứ tự đã được quy định độc lập.

## 20. Cách chẩn đoán một giá trị cấu hình bất ngờ

Khi ứng dụng sử dụng giá trị không như mong đợi, hãy đi theo thứ tự:

1. Xác định tên property chính xác và kiểu đích.
2. Xem default của property nằm ở đâu và có được áp dụng không.
3. Liệt kê các nguồn đang được kích hoạt: file chung, profile, environment, CLI, remote config.
4. Xác định precedence giữa các nguồn trong framework hoặc ứng dụng.
5. Kiểm tra merge semantics ở cấp scalar, object và list.
6. Kiểm tra placeholder, biến môi trường và chuyển đổi kiểu.
7. Xem provenance để biết nguồn thực sự thắng.
8. Kiểm tra validation và policy có thể loại hoặc chuẩn hóa giá trị không.
9. Nếu dùng reload, xác nhận thành phần đã nhận snapshot mới.

Không nên sửa default chỉ vì một môi trường đang bị override; cũng không nên thêm một override mới mà chưa biết nguồn nào đang thắng. Hãy tìm đúng nguồn gốc của giá trị hiệu lực trước khi thay đổi cấu hình.

## 21. Nguyên tắc thiết kế cấu hình khai báo

- Đặt default an toàn và có giải thích; không đặt default giả cho trường bắt buộc.
- Công bố thứ tự ưu tiên giữa các nguồn và giữ nó ổn định.
- Tách precedence khỏi merge semantics; định nghĩa rõ hành vi cho scalar, map, list và null.
- Phân biệt missing, null, empty, defaulted và explicit value.
- Dùng profile để tách cấu hình theo môi trường nhưng phải kích hoạt minh bạch.
- Dùng parameter binding hoặc API cấu hình có kiểu; tránh ghép chuỗi không an toàn.
- Bảo vệ secret và che giá trị nhạy cảm trong log.
- Giữ provenance để giải thích effective value.
- Validate toàn bộ cấu hình sau khi tổng hợp và trước khi ứng dụng bắt đầu phục vụ.
- Nếu reload, dùng snapshot nhất quán và quy tắc rollback rõ ràng.
- Giới hạn quyền override đối với thuộc tính bảo mật hoặc thuộc sở hữu của thành phần khác.

## 22. Câu hỏi để đọc một cấu hình nhiều nguồn

Khi xem một ứng dụng hoặc nền tảng cấu hình, hãy hỏi:

1. Default của mỗi thuộc tính đến từ đâu?
2. Những nguồn nào có thể cung cấp override?
3. Nguồn nào có precedence cao hơn và thứ tự đó có được tài liệu hóa không?
4. Map được merge đệ quy hay thay toàn bộ? List được replace hay append?
5. Missing, null và collection rỗng có ý nghĩa gì?
6. Placeholder được resolve ở giai đoạn nào?
7. Giá trị sai kiểu hoặc ngoài miền bị xử lý thế nào?
8. Có thể biết effective value đến từ nguồn nào không?
9. Secret được lấy, xoay vòng và che log ra sao?
10. Cấu hình được cố định lúc startup hay có thể reload? Nếu reload lỗi thì điều gì xảy ra?

Default, override và precedence là nền tảng để tạo ra một cấu hình hiệu lực có thể dự đoán. Người khai báo chỉ cần cung cấp những giá trị khác với mặc định, còn hệ thống kết hợp các nguồn theo hợp đồng rõ ràng. Khi merge semantics, null handling, validation và provenance cũng được xác định, cấu hình trở thành một đặc tả có thể kiểm thử và giải thích thay vì một tập file mà kết quả phụ thuộc vào thứ tự nạp khó đoán.
