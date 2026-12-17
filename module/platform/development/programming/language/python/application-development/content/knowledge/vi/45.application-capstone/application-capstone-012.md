# Kiểm chứng cấu hình theo môi trường, bảo vệ secret và health check theo trạng thái phục vụ

> **Trọng tâm bài học:** Đối chiếu cấu hình theo môi trường, giới hạn dữ liệu được công bố và diễn giải startup, liveness, readiness bằng bằng chứng đúng vai trò. **Nguyên tắc cốt lõi:** Chỉ kết luận điều hồ sơ chứng minh được; cấu hình đúng, secret đã che và một tín hiệu health thành công không thay thế cho nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập hợp đồng cấu hình có kiểu dữ liệu, miền giá trị, nguồn và ràng buộc chéo.
- Phân biệt cấu hình không hợp lệ với sự cố phụ thuộc trong thời gian phục vụ.
- Nhận ra nơi secret có thể bị đưa nhầm vào tài liệu, log, lỗi hoặc phản hồi API.
- Giải thích riêng startup, liveness và readiness dựa trên một ảnh chụp trạng thái.
- Viết kết luận nghiệm thu có bằng chứng và giới hạn, không biến một mã `200` thành lời cam kết toàn hệ thống hoạt động tốt.

## 1. Bối cảnh và phạm vi đồ án

Một ứng dụng Python có thể nhập thư viện thành công và vẫn chưa đủ điều kiện phục vụ: chọn nhầm môi trường, giữ chế độ debug, thiếu thông tin xác thực hoặc không có phụ thuộc bắt buộc. Ngược lại, cơ sở dữ liệu tạm thời không khả dụng không nhất thiết có nghĩa tiến trình Python phải bị khởi động lại.

Trong đồ án ứng dụng tổng hợp của mô-đun **PYTHON_APPLICATION_DEVELOPMENT**, bài này nối ba quyết định: cấu hình nào được chấp nhận, thông tin nào không được lộ và trạng thái nào cho phép nhận công việc mới. Phạm vi liên quan đến API, cơ sở dữ liệu, tác vụ nền và tiến trình WSGI/ASGI, nhưng không hướng dẫn phát hành hay thao tác với hạ tầng.

**Phạm vi học tập:** toàn bộ ứng dụng, hồ sơ và kết quả dưới đây đều hư cấu, thuộc nhóm phát triển giả định. Chỉ đọc bảng, mảnh dữ liệu tĩnh và suy luận kết quả mong đợi. Không cài đặt, chạy chương trình, chạy bộ kiểm thử, triển khai, gửi yêu cầu health check hoặc kết nối đến dịch vụ. Không tìm, đọc hay sử dụng secret thật. Các nhãn `<REDACTED>`, `FAKE_ONLY` và tên tài nguyên logic không phải thông tin xác thực hoặc địa chỉ sử dụng được.

### 1.1 Ứng dụng Sổ Việc

Nhóm sở hữu ứng dụng Python hư cấu **Sổ Việc** với các thành phần:

| Thành phần logic | Vai trò trong tình huống |
| --- | --- |
| API công việc | Nhận và đọc dữ liệu công việc qua giao diện HTTP |
| Cơ sở dữ liệu chính | Bắt buộc cho mọi thao tác nghiệp vụ của API |
| Hàng đợi xuất báo cáo | Bắt buộc khi tính năng xuất báo cáo được bật |
| Worker xuất báo cáo | Xử lý công việc đã được hàng đợi chấp nhận |
| Bộ nhớ đệm | Tăng tốc đọc; có phương án đọc trực tiếp từ cơ sở dữ liệu |
| Lớp cấu hình chung | Cung cấp chính sách nhất quán cho API, worker và công cụ dòng lệnh |

Đồ án có ba môi trường logic: `development`, `review` và `production`. Chúng không dùng chung dữ liệu hay danh tính dịch vụ. `review` ở đây là môi trường đánh giá bản phát hành giả định, không phải tên tiêu chuẩn của một thư viện.

API và worker là hai vai trò khác nhau. API sẵn sàng nhận yêu cầu chưa chứng minh worker đã xử lý được báo cáo. Hàng đợi tiếp nhận một công việc cũng chưa chứng minh công việc đó đã hoàn tất. Cần giữ những kết luận này tách biệt trong báo cáo.

### 1.2 Ba câu hỏi không thay thế cho nhau

| Câu hỏi | Dữ liệu phù hợp để trả lời | Kết luận không được suy rộng |
| --- | --- | --- |
| Cấu hình có được chấp nhận? | Hợp đồng cấu hình và hồ sơ nguồn đã làm sạch | Không chứng minh kết nối hay quyền truy cập thực tế |
| Secret có được bảo vệ trong hồ sơ? | Danh sách trường được phép xuất hiện và mẫu đã che | Không chứng minh mọi bản sao ngoài hồ sơ đều an toàn |
| Bản sao ứng dụng có sẵn sàng? | Vai trò, giai đoạn phục vụ và bằng chứng phụ thuộc còn mới | Không chứng minh toàn hệ thống đạt mục tiêu chất lượng |

## 2. Xây dựng hợp đồng cấu hình trước khi đọc kết quả

### 2.1 Danh mục trường

Bảng sau là **quy ước của Sổ Việc**, không phải giá trị mặc định của Python hay của một framework.

| Trường logic | Kiểu sau chuẩn hóa | Quy tắc chấp nhận | Phân loại |
| --- | --- | --- | --- |
| `environment` | Tập giá trị đóng | Chỉ `development`, `review`, `production`; bắt buộc khai báo | Không bí mật |
| `debug` | Boolean | `review` và `production` bắt buộc `false` | Không bí mật |
| `exports_enabled` | Boolean | Quyết định hàng đợi có bắt buộc với API hay không | Không bí mật |
| `database_profile` | Nhãn logic | Phải thuộc đúng môi trường đã chọn | Nội bộ, không đưa lên health công khai |
| `queue_profile` | Nhãn logic hoặc không áp dụng | Bắt buộc khi `exports_enabled=true` | Nội bộ |
| `dependency_timeout_ms` | Số nguyên | Từ 100 đến 1000, tính bằng mili giây | Không bí mật |
| `evidence_max_age_ms` | Số nguyên | Từ 1000 đến 10000, tính bằng mili giây | Không bí mật |
| `log_level` | Tập giá trị đóng | `INFO`, `WARNING`, `ERROR`; thêm `DEBUG` chỉ ở `development` | Không bí mật |
| Thông tin xác thực cơ sở dữ liệu | Secret, không có giá trị mẫu dùng được | Bắt buộc theo hồ sơ môi trường; không có fallback mặc định | Bí mật |
| Thông tin xác thực hàng đợi | Secret, không có giá trị mẫu dùng được | Bắt buộc khi bật xuất báo cáo | Bí mật |

Trong hồ sơ mẫu, `database_profile` chỉ có các nhãn `db-dev-fiction`, `db-review-fiction`, `db-prod-fiction`; hàng đợi tương ứng là `queue-dev-fiction`, `queue-review-fiction`, `queue-prod-fiction`. Đây là nhãn để đối chiếu chính sách, không phải hostname, DSN hoặc chuỗi kết nối.

Không dùng một giá trị mặc định như `environment=development` để che việc quên khai báo môi trường. Với trường an toàn như mức log, có thể quy định mặc định rõ ràng. Với trường quyết định danh tính, nguồn dữ liệu hoặc secret, thiếu dữ kiện phải được nhận diện là thiếu.

### 2.2 Chuẩn hóa có giới hạn

Nguồn cấu hình thường biểu diễn giá trị dưới dạng chuỗi. Hợp đồng phải nói rõ chuỗi nào được chấp nhận, thay vì dựa vào cảm giác rằng “trông giống boolean”. Trong Sổ Việc:

- Boolean ở dạng chuỗi chỉ nhận `true` hoặc `false` viết thường. Các biểu diễn khác phải được xác định là ngoài hợp đồng.
- Số nguyên phải có đơn vị trong tên trường. `500` của `dependency_timeout_ms` nghĩa là 500 ms, không phải 500 giây.
- Trường bắt buộc bị thiếu, chuỗi rỗng và chuỗi chỉ gồm khoảng trắng đều bị từ chối.
- Placeholder không được biến thành giá trị hợp lệ chỉ vì không rỗng.
- Không tự cắt, ghép hoặc sửa giá trị secret. Trong bài này không có giá trị secret để xử lý.

Đặc biệt, trong Python, một chuỗi không rỗng như `"false"` có giá trị chân lý là đúng khi được đánh giá như một đối tượng chuỗi. Vì vậy thiết kế chuyển kiểu boolean phải theo hợp đồng, không dùng phép đánh giá chân lý của chuỗi để diễn giải ý nghĩa cấu hình. Xem [quy tắc giá trị chân lý của Python](https://docs.python.org/3/library/stdtypes.html#truth-value-testing).

Các quy tắc trên là chính sách dự án. Nếu dùng một thư viện có tập giá trị chuyển đổi rộng hơn, cần phân biệt khả năng thư viện chấp nhận với yêu cầu dự án cho phép. Không được ghi trong tài liệu rằng hai tập đó tự động giống nhau.

### 2.3 Ràng buộc chéo

Một giá trị riêng lẻ có thể đúng kiểu nhưng cả cấu hình vẫn sai:

| Tổ hợp | Kết luận của hợp đồng |
| --- | --- |
| `production` và `debug=true` | Từ chối vì vi phạm chính sách môi trường |
| `review` và `database_profile=db-prod-fiction` | Từ chối vì sai ranh giới dữ liệu |
| `exports_enabled=true` nhưng thiếu `queue_profile` | Từ chối vì thiếu phụ thuộc đã cam kết |
| `exports_enabled=false` và không có hồ sơ hàng đợi | Có thể chấp nhận đối với API; tính năng xuất phải được biểu diễn là không khả dụng |
| `dependency_timeout_ms=0` | Từ chối vì ngoài miền giá trị |
| `evidence_max_age_ms=5000` và tuổi bằng chứng bằng 5001 ms | Cấu hình vẫn hợp lệ; bằng chứng lúc này đã cũ, ảnh hưởng readiness |

Dòng cuối thể hiện một ranh giới quan trọng: quy tắc về tuổi bằng chứng là cấu hình; tuổi của một bằng chứng cụ thể là trạng thái thay đổi theo thời điểm.

## 3. Xác định nguồn và thứ tự ưu tiên

### 3.1 Phải biết giá trị nào thắng

Khi không bật nguồn CLI và không tùy biến nguồn, Pydantic Settings ưu tiên tham số khởi tạo hơn biến môi trường, rồi đến dotenv, tệp secret và giá trị mặc định. Biến môi trường có thể ghi đè giá trị trong tệp secret. Không nên suy luận rằng nguồn có tên “secret” luôn thắng. Xem [tài liệu chính thức về thứ tự nguồn](https://docs.pydantic.dev/latest/concepts/pydantic_settings/#field-value-priority).

Sổ Việc chọn hợp đồng riêng để việc đọc hồ sơ đơn giản hơn:

| Môi trường | Nguồn cấu hình không bí mật được chấp thuận | Quy tắc với dotenv | Quy tắc với secret |
| --- | --- | --- | --- |
| `development` | Khai báo môi trường, rồi bản mẫu phát triển, rồi mặc định an toàn | Chỉ mẫu hư cấu được nêu rõ trong hồ sơ bài học | Nhãn giả, không có secret thật |
| `review` | Bản khai cấu hình đã duyệt và mặc định an toàn | Không tham gia hợp đồng | Chỉ xem metadata đã làm sạch |
| `production` | Bản khai cấu hình đã duyệt và mặc định an toàn | Không tham gia hợp đồng | Chỉ xem metadata đã làm sạch; không có giá trị trong tài liệu |

Bảng là chính sách để đánh giá thiết kế, không phải cấu hình sẵn có của Pydantic. Nếu một thiết kế dùng Pydantic Settings, hồ sơ phải cho biết cách thiết kế đó đáp ứng chính sách nguồn. Chỉ khai báo thư viện trong danh sách phụ thuộc chưa đủ làm bằng chứng.

Không suy diễn tên biến sai sẽ luôn bị thư viện báo lỗi. Hồ sơ đối chiếu của dự án phải có danh sách tên trường được phép, để một tên nhầm như `debgu` không bị bỏ qua rồi vô tình giữ mặc định. Trong bài chỉ đối chiếu danh sách tĩnh, không đọc môi trường của bất kỳ máy nào.

### 3.2 Ví dụ đọc tĩnh về ghi đè

Giả sử hồ sơ phát triển hư cấu cho biết:

| Trường | Bản mẫu phát triển | Khai báo môi trường giả định | Giá trị hiệu lực theo hợp đồng |
| --- | --- | --- | --- |
| `debug` | `true` | `false` | `false` |
| `log_level` | `DEBUG` | Không khai báo | `DEBUG` |
| `dependency_timeout_ms` | `300` | `500` | `500` ms |

Nếu cùng hồ sơ được gắn nhãn `production`, không được lấy cột bản mẫu phát triển làm fallback. Đó là một hồ sơ sai nguồn và phải bị từ chối, dù từng giá trị riêng lẻ có vẻ phù hợp.

Nguồn của **tên môi trường** cũng cần được ghi nhận. Một tệp phát triển không được tự biến bản khai đánh giá thành `development` để hợp thức hóa debug. Cấu hình của API và worker phải cùng tuân thủ hợp đồng này; không để mỗi vai trò tự diễn giải một bộ quy tắc khác.

### 3.3 Hồ sơ cấu hình đã làm sạch

Mảnh YAML dưới đây là tài liệu tĩnh, không phải tệp để nạp vào ứng dụng:

```yaml
record_kind: fictional_config_review
config_revision: cfg-review-07-fiction
environment: review
role: api
settings:
  debug: false
  exports_enabled: true
  database_profile: db-review-fiction
  queue_profile: queue-review-fiction
  dependency_timeout_ms: 500
  evidence_max_age_ms: 5000
  log_level: INFO
secret_metadata:
  database_credential:
    declared_for_environment: review
    record_status: declared_in_fictional_case
    value: "<REDACTED>"
  queue_credential:
    declared_for_environment: review
    record_status: declared_in_fictional_case
    value: "<REDACTED>"
```

Từ hồ sơ này có thể kết luận rằng các trường không bí mật phù hợp với hợp đồng và hai mục secret đã được khai báo trong tình huống. Không thể kết luận rằng secret tồn tại trên hệ thống thật, chưa hết hạn, có đúng quyền hoặc kết nối thành công. `<REDACTED>` là ký hiệu biên tập, không phải đầu vào được chấp nhận cho một secret thực tế.

Khi dữ kiện bắt buộc chưa có, trạng thái hồ sơ là **chưa đủ bằng chứng**, không phải tự động đạt. Cần giữ cả hai kết luận: “các trường nhìn thấy phù hợp” và “chưa chứng minh được phần đã che”.

## 4. Bảo vệ secret mà vẫn giữ được khả năng giải thích lỗi

### 4.1 Phân loại đúng trước khi che

Secret gồm thông tin xác thực, token, khóa ký và các dữ liệu cấp quyền tương tự. Một chuỗi kết nối có thể chứa cả dữ liệu nội bộ lẫn secret, nên không được coi toàn bộ chuỗi đó là thông tin chẩn đoán vô hại.

Sổ Việc áp dụng nguyên tắc chỉ xuất những trường đã được phép. Báo cáo cấu hình không phải bản sao của đối tượng settings. Phản hồi health không phải nơi hiển thị hồ sơ cấu hình.

| Vị trí | Được phép trong hồ sơ học tập | Không được đưa vào |
| --- | --- | --- |
| Tài liệu cấu hình | Tên trường, kiểu, quy tắc và placeholder đã đánh dấu | Secret hoặc chuỗi kết nối dùng được |
| Thông báo lỗi cấu hình | Mã quy tắc, tên trường an toàn, môi trường logic | Giá trị đầu vào nhạy cảm |
| Log trạng thái | Mã sự kiện, vai trò, phiên bản chính sách, trạng thái tổng quát | Toàn bộ settings, header xác thực, nội dung secret |
| Phản hồi health tối giản | `live`, `ready`, `starting`, `not_ready` | Địa chỉ nội bộ, thông tin xác thực, dấu vết ngăn xếp |
| Bảng tự đối chiếu | `missing`, `placeholder`, `redacted`, `not_applicable` theo dữ kiện đề | Đoán hoặc phục dựng giá trị đã che |

OWASP khuyến nghị giới hạn người và hệ thống được thấy secret, quản lý vòng đời, khả năng thu hồi và tránh ghi secret vào log. Đây là cơ sở cho yêu cầu giảm dữ liệu được xuất ra, không phải yêu cầu người học truy cập kho secret. Xem [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

### 4.2 Che khi biểu diễn không đồng nghĩa mã hóa

Pydantic có `SecretStr` giúp che biểu diễn thông thường và biểu diễn JSON mặc định của giá trị bí mật. Cơ chế này không phải mã hóa hoặc hàng rào truy cập bộ nhớ, cũng không bảo đảm mọi cách ghi log tùy biến đều an toàn. Xem [tài liệu kiểu SecretStr](https://docs.pydantic.dev/latest/api/types/#pydantic.types.SecretStr).

Vì vậy trong thiết kế Python, cần phân biệt:

- **Kiểu dữ liệu bí mật:** hạn chế lộ vô tình qua biểu diễn đối tượng.
- **Chính sách xuất dữ liệu:** chọn rõ từng trường an toàn cho log và phản hồi.
- **Ranh giới truy cập:** chỉ thành phần cần thiết mới được dùng thông tin xác thực trong thiết kế được phê duyệt.
- **Bằng chứng học tập:** chỉ có metadata và placeholder, không có thao tác với secret thật.

Không dựa vào việc thay vài ký tự trong một chuỗi dài để bảo đảm an toàn. Hướng đơn giản hơn cho bài này là không có trường giá trị secret trong đầu ra chẩn đoán ngay từ đầu.

### 4.3 Mẫu thông báo an toàn

Ví dụ một thông báo cấu hình giả định được chấp nhận về mặt nội dung:

```json
{
  "event": "configuration_rejected",
  "rule": "CFG_DEBUG_FORBIDDEN",
  "field": "debug",
  "environment": "production",
  "config_revision": "cfg-prod-08-fiction"
}
```

Thông báo nói đủ để biết sửa nhóm quy tắc nào nhưng không chứa toàn bộ bản khai. Nếu lỗi liên quan đến thông tin xác thực, chỉ ghi mã như `CFG_CREDENTIAL_REQUIRED`; không đính kèm giá trị, đối tượng lỗi thô hoặc chuỗi kết nối.

OWASP liệt kê token, mật khẩu, khóa và chuỗi kết nối cơ sở dữ liệu trong nhóm dữ liệu thường không nên ghi trực tiếp vào log. Hồ sơ bài học dùng đầu ra theo danh sách trường cho phép để tránh phải xử lý lại một bản dump nhạy cảm. Xem [Logging Cheat Sheet, phần Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Nếu một tài liệu giả định bị đánh dấu “có dữ liệu nhạy cảm”, người học chỉ ghi nhận hồ sơ không đạt yêu cầu chia sẻ và cần chủ sở hữu xử lý theo quy trình. Không yêu cầu ai dán secret vào trao đổi để chứng minh lỗi.

## 5. Mô hình health theo khả năng phục vụ

### 5.1 Startup, liveness và readiness

Ba tín hiệu phục vụ ba quyết định khác nhau:

| Tín hiệu | Câu hỏi nghiệp vụ vận hành | Quy ước của Sổ Việc |
| --- | --- | --- |
| Startup | Khởi tạo cục bộ cần thiết đã hoàn tất chưa? | Cấu hình được chấp nhận, tài nguyên cục bộ đã sẵn sàng; không chờ vô hạn phụ thuộc ngoài |
| Liveness | Tiến trình có còn đáp ứng được chức năng cục bộ tối thiểu không? | Không buộc cơ sở dữ liệu, hàng đợi hoặc bộ nhớ đệm phải đang hoạt động |
| Readiness | Bản sao này có nên nhận công việc mới của vai trò đã khai báo không? | Cần startup hoàn tất, không draining và các phụ thuộc bắt buộc có bằng chứng phù hợp còn mới |

Trong Kubernetes, startup probe có thể bảo vệ giai đoạn khởi tạo trước khi liveness/readiness bắt đầu; lỗi liveness có thể dẫn tới khởi động lại, còn lỗi readiness làm bản sao không sẵn sàng nhận lưu lượng qua các Service tương ứng. Bài này chỉ dùng sự phân biệt ý nghĩa, không cấu hình hay thực hiện probe. Xem [tài liệu chính thức về các loại probe](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Một endpoint trả `503` không tự dừng định tuyến hoặc tự khởi động lại tiến trình. Thành phần sử dụng tín hiệu phải có hợp đồng tương ứng. Không có dữ kiện về thành phần đó thì báo cáo chỉ kết luận về tín hiệu của ứng dụng.

### 5.2 Hợp đồng phản hồi logic

Tên đường dẫn sau chỉ là tên giao diện trong thiết kế hư cấu, không phải mục tiêu để gửi yêu cầu:

| Giao diện logic | Điều kiện thành công | Kết quả mong đợi trong hồ sơ |
| --- | --- | --- |
| `/startupz` | Khởi tạo cục bộ đã hoàn tất | `200`, nội dung `{"status":"started"}` |
| `/startupz` | Đang khởi tạo và bộ xử lý HTTP giả định đã sẵn sàng | `503`, nội dung `{"status":"starting"}` |
| `/livez` | Bộ xử lý cục bộ còn đáp ứng theo hợp đồng | `200`, nội dung `{"status":"live"}` |
| `/readyz` | Đủ điều kiện nhận công việc mới | `200`, nội dung `{"status":"ready"}` |
| `/readyz` | Chưa đủ điều kiện nhận công việc mới | `503`, nội dung `{"status":"not_ready"}` |

Nếu cấu hình bị từ chối trước khi có máy chủ HTTP thì không có phản hồi, không ghi tưởng tượng rằng `/readyz` đã trả `503`. Nếu tiến trình không đáp ứng, dữ kiện là **không có phản hồi trong hồ sơ**, không phải một JSON `not_live` mà nó chưa từng tạo ra.

Hợp đồng chọn mã `200` và `503` rõ ràng, không dùng trang HTML đăng nhập, chuyển hướng hoặc thông tin lỗi dài. Những nội dung chi tiết hơn chỉ xuất hiện trong hồ sơ nội bộ đã làm sạch, không nằm trong phản hồi health tối giản.

### 5.3 Điều kiện readiness của API

Sổ Việc quy định API chỉ ready khi đồng thời có:

1. Hồ sơ cấu hình được chấp nhận theo giả định của ca học tập.
2. Khởi tạo cục bộ đã hoàn tất.
3. Không có yêu cầu chuyển sang giai đoạn `draining` trong ảnh chụp trạng thái.
4. Bằng chứng cơ sở dữ liệu chính có kết quả `ok` và còn trong giới hạn tuổi.
5. Nếu bật xuất báo cáo, bằng chứng hàng đợi có kết quả `ok` và còn trong giới hạn tuổi.

Bộ nhớ đệm không bắt buộc vì đề đã cho phương án đọc trực tiếp từ cơ sở dữ liệu. Nếu phương án đó không còn tồn tại, phải đổi hợp đồng; không được vẫn gọi bộ nhớ đệm là “tùy chọn” chỉ để readiness xanh.

Với worker xuất báo cáo, hàng đợi và cơ sở dữ liệu đều bắt buộc. Readiness của API không thay thế readiness của worker. Khi xuất báo cáo tắt, API có thể không cần hàng đợi; điều này không làm worker đang có nhiệm vụ xuất báo cáo trở thành ready.

### 5.4 Bằng chứng phải có tuổi và phạm vi

Một kết quả `ok` không có thời điểm hoặc không rõ vai trò chưa đủ dùng. Trong hồ sơ tĩnh của bài:

- `age_ms` là tuổi của kết quả tại đúng thời điểm ảnh chụp, đã được đề bài cung cấp.
- Bằng chứng còn mới khi `0 <= age_ms <= evidence_max_age_ms`.
- `age_ms` lớn hơn giới hạn, bị thiếu hoặc âm đều không đủ để khẳng định ready.
- `failed`, `unknown` và `stale` đều không đáp ứng yêu cầu của phụ thuộc bắt buộc.
- `unknown` là trạng thái kiến thức của ứng dụng trong bài, không phải tên kết quả probe riêng của một nền tảng.

Tuổi bằng chứng nên dựa trên một thước đo thời gian phù hợp trong thiết kế, không dựa vào trừ hai đồng hồ máy khác nhau mà chưa biết độ lệch. Bài này không thu thập thời gian hay tạo bằng chứng mới.

Các con số 500 ms và 5000 ms là tham số minh họa của đồ án, không phải khuyến nghị chung cho mọi hệ thống. Readiness cần có chi phí và thời gian xử lý hữu hạn. Một thiết kế khiến mỗi lần đọc health phát sinh tác vụ nghiệp vụ, tạo báo cáo hoặc chờ phụ thuộc vô hạn không đáp ứng hợp đồng tối giản của Sổ Việc.

### 5.5 Sơ đồ đọc hồ sơ tĩnh

```mermaid
flowchart TD
    A["Hồ sơ cấu hình và ảnh chụp đã làm sạch"] --> B{"Cấu hình được ca chấp nhận?"}
    B -->|Không| C["Ghi từ chối hoặc thiếu bằng chứng; không suy ra HTTP"]
    B -->|Có| D{"Ảnh chụp có đáp ứng cục bộ?"}
    D -->|Không| E["Ghi không có phản hồi; không bịa mã lỗi"]
    D -->|Có| F["Liveness mong đợi 200"]
    F --> G{"Startup hoàn tất và không draining?"}
    G -->|Không| H["Readiness mong đợi 503"]
    G -->|Có| I["Xác định phụ thuộc bắt buộc theo vai trò và tính năng"]
    I --> J{"Tất cả đều ok và còn mới?"}
    J -->|Không| H
    J -->|Có| K["Readiness mong đợi 200 trong phạm vi ảnh chụp"]
```

Sơ đồ chỉ tổ chức suy luận từ dữ kiện đã có, không mô tả việc gửi yêu cầu. Nhánh cấu hình chưa được chấp nhận dừng kết luận health vì thiếu giả định đầu vào; chỉ ca nêu rõ bị từ chối trước khi có HTTP mới cho kết luận không có phản hồi vì lý do đó. Startup vẫn phải ghi riêng: chưa khởi tạo xong nhưng có bộ xử lý HTTP thì startup mong đợi `503`, còn `draining` sau khởi tạo không làm startup trở lại chưa hoàn tất.

## 6. Đọc các ảnh chụp kết quả mong đợi

### 6.1 Ảnh chụp mẫu

Mảnh dữ liệu sau là **đầu vào hư cấu để suy luận**, không phải kết quả vừa thu từ ứng dụng:

```yaml
record_kind: fictional_service_snapshot
snapshot_id: snap-review-11-fiction
config_revision: cfg-review-07-fiction
role: api
config_accepted_in_case: true
startup_complete: true
local_responsive: true
draining: false
exports_enabled: true
evidence_max_age_ms: 5000
dependencies:
  database:
    result: ok
    age_ms: 1200
  queue:
    result: failed
    age_ms: 300
  cache:
    result: ok
    age_ms: 900
```

Diễn giải từng bước:

1. Ca giả định đã cho `config_accepted_in_case=true`, không cần và không được tìm dữ liệu secret để xác minh lại.
2. Startup hoàn tất và tiến trình đáp ứng cục bộ, nên startup và liveness có kết quả mong đợi `200`.
3. Cơ sở dữ liệu có bằng chứng `ok` còn mới vì 1200 không vượt 5000 ms.
4. Xuất báo cáo đang bật, nên hàng đợi là phụ thuộc bắt buộc. Kết quả hàng đợi là `failed` dù bằng chứng còn mới.
5. Readiness có kết quả mong đợi `503`, `not_ready`. Bộ nhớ đệm tốt không bù cho hàng đợi đang lỗi.

Kết luận đúng là “API chưa nên nhận công việc mới theo hợp đồng của ca này”. Không suy ra tiến trình đã hỏng, không yêu cầu khởi động lại và không suy ra hàng đợi ngoài đời đang có vấn đề.

### 6.2 Ma trận trạng thái

Trừ khi dòng nói khác, giả định cấu hình được chấp nhận, API đã khởi tạo, còn đáp ứng, không draining, xuất báo cáo bật và bằng chứng phụ thuộc còn mới.

| Ca độc lập | Startup mong đợi | Liveness mong đợi | Readiness mong đợi | Lý do |
| --- | --- | --- | --- | --- |
| A. Cơ sở dữ liệu và hàng đợi `ok` | `200` | `200` | `200` | Các điều kiện bắt buộc đều đạt |
| B. Chỉ bộ nhớ đệm `failed` | `200` | `200` | `200` | Phương án đọc trực tiếp vẫn là một phần của hợp đồng |
| C. Cơ sở dữ liệu `failed` | `200` | `200` | `503` | Không bảo đảm được nghiệp vụ cốt lõi |
| D. Hàng đợi `failed` | `200` | `200` | `503` | Tính năng xuất đang được cam kết |
| E. Như D nhưng xuất tắt trong một cấu hình khác đã được chấp nhận | `200` | `200` | `200` | Hàng đợi không còn bắt buộc với API của ca E |
| F. Cơ sở dữ liệu `ok`, tuổi bằng chứng 5001 ms, giới hạn 5000 ms | `200` | `200` | `503` | Bằng chứng thành công đã cũ |
| G. Mọi phụ thuộc `ok`, nhưng `draining=true` | `200` | `200` | `503` | Không nhận thêm công việc mới trong giai đoạn này |
| H. Chưa khởi tạo xong, bộ xử lý HTTP đã đáp ứng | `503` | `200` | `503` | Sống nhưng chưa hoàn tất khởi tạo |
| I. Cấu hình bị từ chối trước khi có máy chủ HTTP | Không có phản hồi | Không có phản hồi | Không có phản hồi | Không được bịa mã HTTP |
| J. Tiến trình không đáp ứng trong ảnh chụp | Không có phản hồi | Không có phản hồi | Không có phản hồi | Không đồng nhất mất phản hồi với một mã lỗi cụ thể |

Ca E là một cấu hình độc lập đã được đề chấp nhận, không phải mẹo tắt tính năng trong ca D để làm tín hiệu xanh. Một thay đổi về tính năng làm thay đổi cam kết phục vụ và phải được ghi nhận riêng.

### 6.3 Không cộng các tín hiệu khác phạm vi

Giả sử API ready, nhưng worker chưa ready. Kết luận phải tách thành:

- API có điều kiện nhận công việc theo hợp đồng API tại ảnh chụp đó.
- Chưa có cơ sở khẳng định chu trình xuất báo cáo hoàn tất được.
- Cần ghi nhận giới hạn đối với kết luận toàn hệ thống, thay vì đổi mọi trạng thái thành một chữ “healthy”.

Trong WSGI/ASGI nhiều worker hoặc nhiều bản sao, một phản hồi còn có phạm vi tiến trình/bản sao đã tạo ra nó. Không dùng một ảnh chụp để nói thay tất cả các bản sao. Với công cụ dòng lệnh, không có lý do phải bịa một endpoint HTTP: báo cáo của nó có thể chỉ mô tả cấu hình được chấp nhận hay bị từ chối trước công việc nghiệp vụ.

## Sản phẩm mẫu: Hồ sơ kết luận đầu-cuối

**Đầu vào và yêu cầu.** Nhóm sở hữu Sổ Việc cần một hồ sơ để người đánh giá đọc lại mà không truy cập ứng dụng. Dùng nguyên bản khai `cfg-review-07-fiction` ở mục 3.3 và ảnh chụp `snap-review-11-fiction` ở mục 6.1. Ca này bổ sung rằng mọi trường không bí mật đến từ bản khai `review` đã duyệt, không dùng dotenv hoặc mẫu phát triển. Việc cấu hình được chấp nhận là **giả định tĩnh đã cho** trong ảnh chụp, không phải kết quả xác thực secret. Đầu ra cần tách nhận xét về cấu hình, dữ liệu chia sẻ và ba tín hiệu phục vụ.

**Bảng quyết định để lập hồ sơ:**

| Thành phần được đối chiếu | Dữ kiện cụ thể | Kết luận có thể ghi |
| --- | --- | --- |
| Nguồn và trường không bí mật | Nguồn `review` đã duyệt; debug tắt; nhãn cơ sở dữ liệu, hàng đợi đúng môi trường; timeout 500 ms và tuổi tối đa 5000 ms trong miền | Phù hợp hợp đồng ở phần quan sát được |
| Secret trong tài liệu | Hai mục chỉ có metadata và `<REDACTED>` | Không có giá trị secret trong mẫu; không suy ra xác thực thực tế |
| Startup | `startup_complete=true`, có đáp ứng cục bộ | Mong đợi `200`, `started` |
| Liveness | `local_responsive=true` | Mong đợi `200`, `live` |
| Readiness API | Xuất bật; cơ sở dữ liệu `ok`, 1200 ms; hàng đợi `failed`, 300 ms; không draining | Mong đợi `503`, `not_ready`; lý do là hàng đợi bắt buộc chưa đạt, không phải bằng chứng cũ |
| Phạm vi | Chỉ vai trò API trong một ảnh chụp hư cấu | Không kết luận worker hoặc toàn bộ chu trình xuất báo cáo đạt |

**Sản phẩm hoàn chỉnh.** Đây là bản ghi kết luận tĩnh, không phải cấu hình hay kết quả chạy mã. Các trường chẩn đoán được chọn theo danh sách cho phép và không sao chép nhánh giá trị secret:

```yaml
record_kind: fictional_review_outcome
contract_revision: so-viec-contract-01-fiction
config_revision: cfg-review-07-fiction
snapshot_id: snap-review-11-fiction
environment: review
role: api
configuration:
  visible_fields: conform_to_contract
  source_policy: approved_review_manifest_only
  accepted_in_case: true
  credential_authentication: not_evaluated
disclosure_review:
  secret_values_in_this_sample: absent
  diagnostic_fields: allowlisted
expected_health:
  startup:
    http_status: 200
    status: started
  liveness:
    http_status: 200
    status: live
  readiness:
    http_status: 503
    status: not_ready
    reason_code: REQUIRED_QUEUE_FAILED
limits:
  - static_reasoning_only
  - no_real_credential_assurance
  - no_worker_or_system_wide_assurance
```

Ba lựa chọn thiết kế cần bảo vệ trong phần giải trình:

1. **Giữ cặp mã bản khai và ảnh chụp:** người đọc lần lại được chính sách cùng trạng thái đã dùng; không trộn bằng chứng của lần đánh giá khác.
2. **Tách chấp nhận trong ca khỏi xác thực credential:** giả định phục vụ cho suy luận không biến metadata đã che thành bằng chứng đăng nhập được. Đây là lý do có trường `credential_authentication: not_evaluated` ngay trong đầu ra.
3. **Tách readiness khỏi liveness và khỏi thông tin chi tiết công khai:** hàng đợi lỗi làm API chưa ready khi xuất bật, nhưng không phủ định khả năng đáp ứng cục bộ. `reason_code` thuộc hồ sơ nội bộ đã làm sạch; phản hồi health logic vẫn chỉ là `{"status":"not_ready"}`.

**Nhánh biên độc lập.** Ở ảnh chụp hư cấu `snap-review-12-fiction`, giữ các dữ kiện khác nhưng hàng đợi `ok`, `age_ms=5001`. Readiness vẫn mong đợi `503`; mã lý do trong hồ sơ đổi thành `REQUIRED_QUEUE_EVIDENCE_STALE` vì 5001 vượt 5000 ms. Nếu tuổi bằng 5000 ms thì nhánh này mong đợi `200`; nếu thiếu tuổi thì ghi thiếu bằng chứng, không tự điền. Các kết quả này không yêu cầu tạo thêm ảnh chụp hoặc gọi đến hệ thống nào.

## Bài thực hành

Không có bước chạy mã hoặc gọi mạng trong bài tập. Dùng đúng dữ kiện từng ca; các ca độc lập, không nối thành chuỗi thao tác trên hệ thống.

### Đề bài

**Ca 1: Chọn sai nguồn.** Hồ sơ gắn `environment=review`, có `debug=false`, nhưng nguồn duy nhất của `database_profile` là bản mẫu phát triển với nhãn `db-dev-fiction`. Hai mục secret chỉ có metadata đã che. Hãy nêu quy tắc vi phạm và giới hạn kết luận về secret.

**Ca 2: Placeholder không phải secret.** Một bảng cấu hình giả định ghi thông tin xác thực bắt buộc là `FAKE_ONLY`, đồng thời tác giả đánh dấu “đã xác thực hợp lệ”. Không có dữ kiện khác. Hồ sơ này có đủ để kết luận được chấp nhận không? Không tìm thêm giá trị thay thế.

**Ca 3: Biên tuổi bằng chứng.** API đã khởi tạo, đang đáp ứng, không draining, cấu hình được ca học tập chấp nhận và xuất báo cáo tắt. Cơ sở dữ liệu `ok`, `age_ms=5000`, giới hạn 5000 ms; bộ nhớ đệm `failed`. Hãy xác định readiness theo quy ước biên đã cho.

**Ca 4: Thiếu dữ kiện.** Như ca 3, nhưng bỏ `age_ms` của cơ sở dữ liệu. Người viết báo cáo giữ readiness `200` vì có chữ `ok`. Hãy sửa kết luận, không bổ sung tuổi bằng chứng tự đoán.

**Ca 5: Giai đoạn ngừng nhận việc mới.** API đã khởi tạo, đang đáp ứng cục bộ và cấu hình được ca chấp nhận. Tất cả phụ thuộc bắt buộc có bằng chứng tốt còn mới, nhưng `draining=true`. Còn ba công việc đang xử lý theo dữ kiện giả định. Hãy xác định readiness và giải thích vì sao liveness không phải tín hiệu “đã xử lý xong mọi công việc”.

**Ca 6: Khác vai trò.** API có xuất báo cáo tắt, cơ sở dữ liệu tốt, hàng đợi lỗi; API đáp ứng đủ các điều kiện khác. Trong ca độc lập của worker xuất báo cáo, hàng đợi cũng lỗi và các điều kiện khác đạt. Hãy đưa kết luận riêng cho từng vai trò.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

| Ca | Kết luận mong đợi | Căn cứ cần nêu |
| --- | --- | --- |
| 1 | Từ chối hồ sơ cấu hình | Nguồn phát triển không được tham gia `review`; nhãn dữ liệu không đúng môi trường. Metadata đã che không chứng minh secret thật hợp lệ hay không hợp lệ |
| 2 | Không đủ cơ sở đánh dấu đạt; placeholder không đáp ứng trường secret bắt buộc | `FAKE_ONLY` là nhãn giả. Không có bằng chứng cho lời khẳng định của tác giả |
| 3 | Readiness `200` trong ca giả định | Biên được định nghĩa bao gồm 5000 ms; bộ nhớ đệm tùy chọn; hàng đợi không bắt buộc vì xuất tắt |
| 4 | Readiness `503` theo chính sách chưa đủ bằng chứng | Thành công không có tuổi không chứng minh tính còn mới |
| 5 | Readiness `503`; liveness vẫn `200` nếu đáp ứng cục bộ | Không nhận việc mới khác với đã hoàn tất việc cũ; còn ba việc không tự cho biết kết quả cuối cùng |
| 6 | Readiness API `200`; worker `503` theo hợp đồng của từng vai trò | Hàng đợi tùy điều kiện với API nhưng bắt buộc với worker xuất báo cáo |

Một câu trả lời tốt cần ghi rõ đây là **kết quả mong đợi theo hợp đồng và dữ kiện tĩnh**. Không viết “đã xác nhận trên production”, “đã chạy thành công” hoặc “secret an toàn tuyệt đối”.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao chuỗi `"false"` không thể được diễn giải an toàn chỉ bằng giá trị chân lý của đối tượng Python?
2. Khi dùng thứ tự nguồn mặc định của Pydantic Settings và không bật CLI, tệp secret có luôn thắng biến môi trường không? Điều đó ảnh hưởng cách đọc hồ sơ thế nào?
3. `SecretStr` giúp che biểu diễn thông thường nhưng vì sao vẫn cần danh sách trường được phép xuất ra?
4. Tại sao một cấu hình đúng kiểu và đúng chính sách chưa chứng minh được readiness?
5. Một bản sao có readiness `200` cho phép kết luận gì về các bản sao khác và kết quả hoàn tất nghiệp vụ?
6. Nếu chỉ có tín hiệu ứng dụng `503`, vì sao chưa thể kết luận rằng hệ thống đã ngừng định tuyến hoặc đã khởi động lại tiến trình?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Chuỗi `"false"` không rỗng nên có giá trị chân lý đúng khi được xét như một đối tượng chuỗi. Muốn biết ý nghĩa cấu hình phải đối chiếu tập chuỗi boolean được hợp đồng chấp thuận, tránh bật nhầm một cờ.
2. Không. Trong điều kiện nêu ở câu hỏi, biến môi trường có ưu tiên cao hơn dotenv và tệp secret; cần ghi nguồn hiệu lực thay vì suy từ tên nguồn. Chính sách nguồn của Sổ Việc là hợp đồng riêng, không tự có nhờ chọn thư viện.
3. Che biểu diễn không phải mã hóa hay kiểm soát mọi đường xuất dữ liệu tùy biến. Danh sách trường cho phép giới hạn ngay nội dung đầu ra, thay vì trông cậy vào việc che toàn bộ settings sau khi đã sao chép.
4. Cấu hình quy định điều kiện và cam kết, còn readiness cần trạng thái đúng vai trò tại ảnh chụp: khởi tạo hoàn tất, không draining và bằng chứng phụ thuộc bắt buộc còn mới. Một hợp đồng hợp lệ vẫn có thể đi cùng bằng chứng phụ thuộc `failed`.
5. Chỉ kết luận bản sao đã tạo tín hiệu đủ điều kiện nhận việc theo hợp đồng tại thời điểm đó. Không có bằng chứng cho bản sao khác hoặc việc hoàn tất một nghiệp vụ nhiều bước, nên không suy rộng thành toàn hệ thống thành công.
6. `503` là tín hiệu do ứng dụng biểu diễn theo hợp đồng; thành phần sử dụng tín hiệu còn có chính sách và trạng thái riêng. Không có dữ kiện về thành phần đó thì không được khẳng định tác động định tuyến hay khởi động lại đã xảy ra.

</details>

## 7. Hồ sơ nghiệm thu

### 7.1 Hồ sơ đủ để người khác đọc lại

Đối với phần đồ án này, sản phẩm học tập là một bản kết luận tĩnh có:

- Phiên bản hợp đồng, môi trường logic, vai trò và mã ảnh chụp hư cấu.
- Bảng trường không bí mật cùng nguồn hiệu lực; không có giá trị secret.
- Các mục còn thiếu bằng chứng, tách khỏi mục đã đối chiếu đạt.
- Kết luận riêng cho cấu hình, chính sách xuất dữ liệu, startup, liveness và readiness.
- Mỗi kết luận readiness chỉ rõ phụ thuộc nào bắt buộc và bằng chứng có còn mới không.
- Giới hạn phạm vi: không có kết nối thực tế, không có xác thực secret, không suy rộng sang mọi bản sao hoặc toàn bộ chu trình nghiệp vụ.

Mẫu kết luận ngắn cho ảnh chụp ở mục 6:

> Theo `cfg-review-07-fiction` và `snap-review-11-fiction`, API đã hoàn tất khởi tạo và còn đáp ứng cục bộ. Readiness mong đợi là `503` vì xuất báo cáo bật nhưng bằng chứng hàng đợi là `failed`. Hồ sơ không chứa giá trị secret; metadata không chứng minh khả năng xác thực thực tế. Đây là đối chiếu tĩnh, không phải kết quả chạy ứng dụng.

## Lỗi thường gặp và cách sửa

| Kết luận sai / biểu hiện | Nguyên nhân hoặc hệ quả trong hồ sơ | Cách sửa cụ thể |
| --- | --- | --- |
| “Cổng mở nên ứng dụng phục vụ được” | Nhầm khả năng kết nối với khả năng nghiệp vụ; bỏ qua phụ thuộc bắt buộc | Khả năng chấp nhận kết nối chưa chứng minh nghiệp vụ hoặc phụ thuộc bắt buộc đạt. Ghi rõ readiness còn cần những bằng chứng nào theo vai trò |
| “Health trả `200` nên báo cáo chắc chắn hoàn tất” | Gom nhận việc và hoàn tất thành một trạng thái, khiến nghiệm thu cả chu trình không có căn cứ | Cần biết tín hiệu thuộc vai trò nào và hợp đồng của nó; nhận việc không đồng nghĩa hoàn tất. Tách kết luận API, worker và kết quả nghiệp vụ |
| “Cơ sở dữ liệu lỗi nên liveness phải lỗi” | Đưa trạng thái phụ thuộc vào sai tín hiệu, dễ tạo khuyến nghị khởi động lại không có căn cứ | Với hợp đồng này, đó là lý do chưa ready; tiến trình có thể vẫn sống. Ở ca C, giữ liveness mong đợi `200`, readiness `503` |
| “Secret đã được bọc kiểu bí mật nên có thể dump mọi settings” | Coi che biểu diễn là bảo đảm cho mọi đường xuất dữ liệu; có thể làm lộ dữ liệu ngoài danh sách cho phép | Chỉ xuất danh sách trường cho phép; không dựa vào một lớp che biểu diễn. Thay ý định dump bằng mẫu sự kiện tối giản ở mục 4.3 |
| “Đã che giá trị thì không cần nói nguồn” | Mất bằng chứng về ranh giới môi trường; nhãn `review` có thể che một nguồn phát triển không được phép | Nguồn và môi trường vẫn cần được mô tả bằng metadata không nhạy cảm. Ghi loại nguồn và môi trường khai báo, không yêu cầu giá trị secret |
| “Thiếu dữ kiện thì dùng mặc định cho xanh” | Biến sự thiếu hiểu biết thành bằng chứng thành công, đặc biệt khi thiếu tuổi hoặc phạm vi | Ghi chưa đủ bằng chứng; không biến thiếu thông tin thành đạt. Với `age_ms` bị thiếu của phụ thuộc bắt buộc, readiness mong đợi `503` |
| “Cấu hình hợp lệ nên đang kết nối được” | Nhầm kết quả đối chiếu cấu trúc với trạng thái thay đổi theo thời điểm | Hợp lệ về cấu trúc và chính sách chưa chứng minh trạng thái phục vụ. Tách `accepted_in_case` khỏi bằng chứng phụ thuộc và khỏi xác thực credential |
| “Readiness `503` nghĩa mọi lưu lượng đã dừng ngay” | Bỏ qua thành phần sử dụng tín hiệu và phạm vi thời điểm; báo cáo khẳng định hiệu lực chưa được chứng minh | Đó là tín hiệu ứng dụng; hiệu lực định tuyến còn phụ thuộc thành phần sử dụng tín hiệu. Chỉ ghi “chưa nên nhận việc mới theo hợp đồng”, không ghi “đã dừng mọi lưu lượng” |

## Checklist nghiệm thu

Chỉ đánh dấu bằng việc đối chiếu hồ sơ học tập, không dùng thao tác trên ứng dụng thật:

- [ ] Hồ sơ ghi đủ phiên bản hợp đồng, môi trường, vai trò, mã bản khai và mã ảnh chụp hư cấu.
- [ ] Từng trường bắt buộc không bí mật có kiểu, miền giá trị và đơn vị; thiếu hoặc sai trường được ghi rõ, không tự bù bằng mặc định.
- [ ] Bảng nguồn hiệu lực không lấy mẫu phát triển hoặc dotenv làm fallback cho `review` hay `production`.
- [ ] Các ràng buộc chéo được đối chiếu: debug theo môi trường, nhãn dữ liệu đúng môi trường và hàng đợi khi xuất báo cáo bật.
- [ ] Mẫu tài liệu chỉ có metadata đã làm sạch và placeholder; không có secret dùng được, chuỗi kết nối hoặc giá trị đã phục dựng.
- [ ] Log giả định và phản hồi health chỉ chứa trường được phép; không đính kèm toàn bộ settings hoặc lỗi thô.
- [ ] Startup, liveness và readiness có kết luận riêng; không ghi một mã HTTP khi ca chỉ cho biết chưa có bộ xử lý hoặc không có phản hồi.
- [ ] Danh sách phụ thuộc bắt buộc nêu rõ vai trò và cờ tính năng; bộ nhớ đệm chỉ tùy chọn khi còn phương án đọc trực tiếp.
- [ ] Kết luận readiness xét `draining` và tuổi từng bằng chứng bắt buộc; biên 5000 ms được nhận, 5001 ms hoặc thiếu tuổi không được coi là mới.
- [ ] Mỗi kết luận ghi là kết quả mong đợi từ dữ kiện tĩnh, không xác nhận secret thật, mọi bản sao hoặc kết quả nghiệp vụ toàn hệ thống.

Điểm cốt lõi của phần đồ án là giữ đúng ranh giới bằng chứng: cấu hình hợp lệ quyết định điều kiện khởi tạo, chính sách xuất dữ liệu bảo vệ thông tin, còn readiness phản ánh khả năng nhận công việc mới của một vai trò tại một thời điểm. Ba lớp bổ sung cho nhau nhưng không được dùng thay nhau.

## Tài liệu tham khảo

- [Pydantic Settings: quản lý cấu hình và thứ tự nguồn](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
  Tra mục **Field value priority** để phân biệt ưu tiên mặc định với chính sách nguồn riêng của đồ án.
- [Pydantic: kiểu SecretStr](https://docs.pydantic.dev/latest/api/types/#pydantic.types.SecretStr)
  Tra phạm vi che biểu diễn và giới hạn của biểu diễn JSON mặc định.
- [Kubernetes: liveness, readiness và startup](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
  Tra ý nghĩa từng tín hiệu và vai trò của thành phần sử dụng chúng; không dùng làm hướng dẫn thao tác trong bài.
- [OWASP: quản lý secret](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
  Tra nguyên tắc truy cập tối thiểu và vòng đời secret để giải thích giới hạn của metadata đã che.
- [OWASP: dữ liệu cần loại khỏi log](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)
  Tra nhóm dữ liệu không nên ghi trực tiếp vào log, nhất là credential và chuỗi kết nối.
- [Python: quy tắc giá trị chân lý](https://docs.python.org/3/library/stdtypes.html#truth-value-testing)
  Tra khác biệt giữa chuỗi không rỗng và ý nghĩa boolean mong muốn của một trường cấu hình.

Các tài liệu trên làm căn cứ cho khái niệm và giới hạn công cụ. Tên ứng dụng, hợp đồng cấu hình, ngưỡng tuổi bằng chứng, ma trận và đáp án là thiết kế hư cấu riêng của bài, không phải thông số mặc định hoặc chứng nhận của các dự án được dẫn nguồn.
