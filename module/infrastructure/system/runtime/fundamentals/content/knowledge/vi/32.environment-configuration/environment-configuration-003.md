# Kiểu dữ liệu, kiểm tra giá trị và lỗi cấu hình

## 1. Vì sao cấu hình cần kiểu dữ liệu và kiểm tra giá trị?

Cấu hình quyết định chương trình khởi động và vận hành trong môi trường cụ thể: cổng mạng, đường dẫn dữ liệu, timeout, giới hạn bộ nhớ, số worker, chế độ bảo mật, endpoint và nhiều tham số khác. Nguồn cấu hình thường lưu giá trị dưới dạng văn bản hoặc cấu trúc dữ liệu tổng quát, trong khi chương trình cần giá trị có kiểu và có ý nghĩa rõ ràng.

Nếu chương trình chỉ đọc một chuỗi rồi dùng ngay, lỗi có thể xuất hiện muộn và khó chẩn đoán:

- Giá trị cổng chứa chữ thay vì số nguyên.
- Timeout âm hoặc lớn hơn giới hạn API.
- Boolean được viết thành chuỗi mà parser hiểu khác kỳ vọng.
- Đường dẫn tương đối được tính từ working directory không đúng.
- Hai tùy chọn loại trừ lẫn nhau cùng được bật.
- Một trường bắt buộc bị thiếu nhưng chương trình âm thầm dùng giá trị mặc định.
- Cấu hình mới được nạp một phần, khiến các thành phần nhìn thấy trạng thái không nhất quán.

Bài học thuộc chương **Cấu hình môi trường** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong module này là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào.

**Ý chính:** cấu hình cần được phân tích cú pháp, chuyển sang kiểu dữ liệu đúng, kiểm tra miền giá trị và kiểm tra các quan hệ nghiệp vụ trước khi được sử dụng. Lỗi cấu hình nên được phát hiện sớm, chỉ rõ trường và nguyên nhân, đồng thời không làm lộ bí mật.

## 2. Ba bước: parse, type check và validate

Ba hoạt động thường được gọi chung là validation nhưng có mục tiêu khác nhau:

1. **Parsing:** đọc biểu diễn đầu vào và chuyển nó thành giá trị có cấu trúc. Ví dụ chuỗi 3000 được phân tích thành số nguyên.
2. **Type checking/conversion:** xác định giá trị có đúng kiểu mà cấu hình yêu cầu hay không. Ví dụ một trường port cần integer, không phải boolean hay list.
3. **Validation:** kiểm tra giá trị có hợp lệ theo quy tắc của chương trình hay không. Ví dụ port phải nằm trong miền cho phép, timeout phải dương và endpoint phải dùng scheme được hỗ trợ.

Ví dụ:

~~~text
input text: "4500"
        |
        v
parse integer
        |
        v
typed value: 4500
        |
        v
validate range: 1..65535
        |
        v
accepted configuration
~~~

Parsing thành công không đồng nghĩa cấu hình hợp lệ. Số 90000 có thể parse thành integer thành công nhưng không hợp lệ nếu được dùng làm TCP port.

## 3. Cấu hình có schema và contract

**Configuration schema** mô tả hình dạng và quy tắc của cấu hình. Một schema thường xác định:

- Tên trường và vị trí của trường.
- Kiểu dữ liệu.
- Trường bắt buộc hay tùy chọn.
- Giá trị mặc định nếu có.
- Miền giá trị hoặc tập giá trị được phép.
- Quan hệ giữa các trường.
- Phiên bản schema và quy tắc tương thích.
- Mức độ nhạy cảm của dữ liệu.

Schema có thể được thể hiện bằng tài liệu, cấu trúc dữ liệu, code hoặc định dạng khai báo. Dù biểu diễn thế nào, contract phải đủ rõ để người cung cấp cấu hình và chương trình hiểu giống nhau.

### Ví dụ schema khái niệm

~~~text
server.port:
    type: integer
    required: true
    minimum: 1
    maximum: 65535

server.read_timeout:
    type: duration
    required: false
    default: 5 seconds
    minimum: 0

server.tls.enabled:
    type: boolean
    required: true
~~~

Các giới hạn ở đây chỉ minh họa. Giá trị thật cần theo protocol và yêu cầu sản phẩm.

## 4. Kiểu chuỗi (string)

Chuỗi thường dùng cho:

- Tên, nhãn và chế độ.
- Đường dẫn hoặc URI trước khi parse.
- Tên host, username hoặc identifier.
- Mẫu biểu thức và định dạng.
- Nội dung văn bản cấu hình.

Không phải trường nào nhận chuỗi cũng chấp nhận mọi chuỗi. Cần kiểm tra:

- Có cho phép rỗng không?
- Có cho phép chỉ chứa khoảng trắng không?
- Có giới hạn độ dài không?
- Có quy tắc Unicode/encoding không?
- Có phân biệt hoa thường không?
- Có cần chuẩn hóa whitespace hoặc Unicode không?
- Chuỗi có chứa ký tự điều khiển hoặc ký tự cấm không?

Không nên tự động trim hoặc lowercase mọi chuỗi. Việc chuẩn hóa phải phù hợp contract; ví dụ password hoặc token có thể phân biệt chính xác từng ký tự.

## 5. Kiểu Boolean

Boolean biểu diễn hai trạng thái true/false. Khi nguồn là văn bản, parser cần định nghĩa rõ những cách viết được chấp nhận.

Ví dụ một contract nghiêm ngặt có thể chấp nhận:

~~~text
true
false
~~~

Một contract khác có thể chấp nhận thêm TRUE/FALSE hoặc yes/no. Điều quan trọng là không để mỗi thành phần tự diễn giải theo cách khác nhau.

### Những lỗi thường gặp

- Coi mọi chuỗi khác false là true.
- Dùng chuỗi "false" trong điều kiện kiểm tra chuỗi không rỗng, dẫn tới kết quả true.
- Chấp nhận tùy tiện các giá trị như on, enabled, 1 mà không ghi rõ.
- Dùng giá trị thiếu như false dù trường đó bắt buộc phải khai báo.

Nếu cấu hình sai, nên báo rõ trường boolean có giá trị không hợp lệ và tập biểu diễn được chấp nhận.

## 6. Kiểu số nguyên (integer)

Integer thường dùng cho:

- Port hoặc mã trạng thái.
- Số worker và số lần retry.
- Kích thước phần tử hoặc giới hạn hàng đợi.
- Số lượng connection.
- Giới hạn số request.

Kiểm tra số nguyên cần quan tâm:

- Đầu vào có parse được thành integer không?
- Có phần thập phân không?
- Có dấu âm không?
- Có vượt giới hạn biểu diễn của kiểu không?
- Có vượt miền nghiệp vụ không?
- Có nguy cơ overflow khi tính toán tiếp theo không?

Không nên parse số thực rồi cắt phần thập phân để biến thành integer trừ khi contract cho phép. Ví dụ 3.9 không tự động có nghĩa là 3 worker.

## 7. Kiểu số thực và số thập phân

Số thực thường dùng cho tỷ lệ, hệ số, ngưỡng hoặc phép đo. Tuy nhiên, cần chọn representation phù hợp:

- Binary floating-point phù hợp với nhiều phép tính khoa học/kỹ thuật nhưng có sai số biểu diễn.
- Decimal/fixed-point phù hợp hơn với một số giá trị tiền tệ hoặc phép tính cần quy tắc thập phân rõ.
- Integer có đơn vị tường minh có thể phù hợp cho một số ngưỡng và bộ đếm.

Validation cần kiểm tra:

- Giá trị có parse được không?
- Có phải NaN hoặc infinity không?
- Có nằm trong range không?
- Có cần finite value không?
- Độ chính xác/scale có phù hợp không?
- Locale có làm dấu phẩy và dấu chấm bị hiểu khác không?

Với cấu hình máy, nên dùng format số không phụ thuộc locale để cùng một file có ý nghĩa nhất quán trên các host.

## 8. Kiểu enum và tập giá trị hữu hạn

Enum biểu diễn một trong các lựa chọn đã định nghĩa:

~~~text
log.level:
    TRACE
    DEBUG
    INFO
    WARN
    ERROR
~~~

Enum giúp tránh chuỗi tự do như inf, warningg hoặc debg. Parser có thể quy định phân biệt hoa thường hoặc chuẩn hóa chữ hoa/thường trước khi kiểm tra.

Khi thêm giá trị enum mới:

- Runtime/consumer cũ có thể không hiểu giá trị đó.
- Cấu hình mới có thể không tương thích với phiên bản cũ.
- Cần quy định hành vi khi gặp giá trị không biết.

Không nên âm thầm chuyển một enum không hợp lệ về giá trị mặc định nếu việc đó làm thay đổi mức bảo mật hoặc hành vi quan trọng.

## 9. Kiểu duration và đơn vị thời gian

Duration biểu diễn khoảng thời gian, ví dụ timeout, retry delay hoặc thời gian giữ cache. Đầu vào có thể là:

- Số nguyên theo đơn vị đã quy định.
- Chuỗi có hậu tố như ms, s, m hoặc h.
- Cấu trúc gồm value và unit.

Không nên dùng một số trần nếu không rõ đơn vị. Giá trị 500 có thể là 500 ms, 500 giây hoặc 500 phút tùy contract.

### Kiểm tra duration

- Đơn vị có được hỗ trợ không?
- Giá trị có âm hoặc bằng 0 không?
- Có vượt giới hạn API/timer không?
- Chuyển đổi đơn vị có overflow không?
- Có bị làm tròn khi chuyển sang tick hoặc millisecond không?
- Đây là duration tương đối hay một instant theo lịch?

Timeout thường là duration. Thời điểm chạy lúc 09:00 là lịch dân sự và cần timezone/calendar semantics, không phải duration.

## 10. Kiểu kích thước dữ liệu và đơn vị byte

Kích thước bộ nhớ, file hoặc buffer cần đơn vị rõ:

- B (byte).
- KiB = 1024 byte.
- MiB = 1024 KiB.
- GiB = 1024 MiB.
- kB, MB, GB theo hệ thập phân nếu contract sử dụng.

Không nên dùng MB và MiB thay thế cho nhau mà không xác định quy ước.

Validation cần kiểm tra:

- Đơn vị có được hỗ trợ không?
- Phép nhân đổi đơn vị có overflow không?
- Giá trị có phù hợp giới hạn OS/runtime không?
- Giá trị có vượt ngân sách tổng khi cộng nhiều vùng không?
- Có cần alignment hoặc bội số nhất định không?

Ví dụ, buffer size cần ít nhất một byte và không vượt maximum được hỗ trợ; memory budget tổng còn phải tính stack, native memory và overhead.

## 11. Kiểu đường dẫn (path)

Path cấu hình thường chỉ file hoặc thư mục mà chương trình cần đọc/ghi. Một path cần được diễn giải theo môi trường:

- Absolute path hay relative path?
- Relative path được tính từ working directory, file cấu hình hay application directory?
- Path có được chuẩn hóa separator không?
- Có symlink hoặc path traversal không?
- Tài nguyên có tồn tại không?
- Process có quyền đọc/ghi không?
- Path có trỏ tới đúng loại tài nguyên (file hay directory) không?

Không nên chỉ kiểm tra chuỗi path khác rỗng rồi kết luận sử dụng được. Việc kiểm tra quyền hoặc tồn tại có thể thay đổi giữa validation và thời điểm sử dụng; ứng dụng vẫn phải xử lý lỗi I/O thực tế.

## 12. Kiểu URI, endpoint và địa chỉ mạng

Endpoint có thể gồm scheme, host, port, path và query. Cần kiểm tra:

- Scheme có được hỗ trợ không?
- Host có parse được không?
- Port có nằm trong range hợp lệ không?
- Path/query có đúng format không?
- TLS có bắt buộc với scheme hoặc môi trường này không?
- Host có resolve được không?
- Kết nối có thực sự thành công không?

Parse URI thành công không bảo đảm host tồn tại hoặc dịch vụ đang sẵn sàng. Validation cấu hình nên phân biệt lỗi cú pháp với lỗi kết nối ở runtime.

## 13. List, map và cấu trúc lồng nhau

Cấu hình có thể chứa list hoặc map:

~~~text
workers:
    - name: ingest
      concurrency: 4
    - name: export
      concurrency: 2

features:
    compression: true
    metrics: false
~~~

Kiểm tra cấu trúc cần xác định:

- List có được rỗng không?
- Có cho phép phần tử trùng không?
- Map có chấp nhận key không biết không?
- Tên phần tử có unique không?
- Độ sâu và kích thước cấu trúc có giới hạn không?
- Trường con nào bắt buộc?
- Có giới hạn tổng số phần tử không?

Không nên chấp nhận cấu trúc lồng nhau không giới hạn từ nguồn không tin cậy; parser cần giới hạn kích thước, độ sâu và số phần tử để tránh tiêu thụ tài nguyên quá mức.

## 14. Kiểu nullable và sự khác nhau giữa missing, null, empty

Ba trạng thái thường bị nhầm:

- **Missing:** trường không xuất hiện trong cấu hình.
- **Null:** trường có mặt nhưng được gán giá trị null theo định dạng.
- **Empty:** trường có giá trị rỗng, ví dụ chuỗi rỗng hoặc list rỗng.

Chúng có thể mang ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa có thể có |
| --- | --- |
| Missing | Dùng default, kế thừa nguồn thấp hơn hoặc báo thiếu trường |
| Null | Chủ động xóa giá trị/kế thừa hoặc biểu thị không có giá trị |
| Empty string | Chuỗi được cung cấp nhưng không có ký tự |
| Empty list/map | Có cấu trúc nhưng không có phần tử |

Contract phải xác định từng trường hợp. Không nên tự coi missing, null và empty là tương đương.

## 15. Giá trị mặc định (default)

Default giúp cấu hình ngắn gọn và cung cấp hành vi ban đầu. Nhưng default cũng có thể che giấu lỗi nếu dùng sai.

Một default tốt cần:

- Được ghi rõ trong tài liệu/schema.
- An toàn và phù hợp với đa số trường hợp.
- Không tạo quyền truy cập quá rộng.
- Không làm mất khả năng phát hiện thiếu cấu hình bắt buộc.
- Có thể quan sát được khi cần chẩn đoán.

### Không phải trường nào cũng nên có default

Ví dụ, endpoint bắt buộc của một dependency có thể cần được khai báo rõ. Nếu tự động dùng localhost hoặc một endpoint giả định, ứng dụng có thể kết nối nhầm dịch vụ mà không báo lỗi cấu hình ban đầu.

Default cho security mode, credential, encryption hoặc data path cần đặc biệt thận trọng.

## 16. Cấu hình có thể đến từ nhiều nguồn

Một ứng dụng có thể lấy cấu hình từ:

- Giá trị mặc định trong chương trình.
- File cấu hình.
- Environment variables.
- Command-line arguments.
- Secret manager.
- Configuration service từ xa.
- Tham số do orchestration platform cung cấp.
- Giá trị được truyền trực tiếp khi tạo component.

Khi có nhiều nguồn, cần định nghĩa thứ tự ưu tiên rõ. Ví dụ một contract có thể dùng:

~~~text
built-in defaults
    < configuration file
    < environment variables
    < command-line arguments
    < explicit runtime override
~~~

Đây chỉ là một ví dụ. Không có thứ tự ưu tiên chung cho mọi ứng dụng.

## 17. Merge và precedence giữa các nguồn

Việc hợp nhất cấu hình cần xác định:

- Nguồn nào ưu tiên cao hơn?
- Map được merge đệ quy hay thay toàn bộ?
- List được nối thêm hay thay thế?
- Giá trị null có xóa giá trị nguồn thấp hơn không?
- Một nguồn có thể xóa key đã được khai báo ở nguồn khác không?
- Có ghi nhận nguồn gốc của giá trị cuối cùng không?

Ví dụ, file cấu hình khai báo 4 worker và environment variable khai báo 8. Nếu environment có ưu tiên cao hơn, giá trị hiệu lực là 8. Hệ thống nên có cách giải thích giá trị cuối cùng đến từ đâu mà không tiết lộ secret.

Không merge ngầm theo quy tắc không được tài liệu hóa; hành vi list/map khác nhau có thể làm thay đổi cấu hình đáng kể.

## 18. Ép kiểu ngầm (implicit coercion)

Coercion là chuyển giá trị từ kiểu này sang kiểu khác. Ép kiểu ngầm có thể tiện nhưng cũng dễ che lỗi:

- Chuỗi "12" thành integer 12.
- Chuỗi "false" bị coi là true vì không rỗng.
- Số thực 2.8 bị cắt thành integer 2.
- Chuỗi rỗng bị chuyển thành 0.
- Giá trị null bị chuyển thành false hoặc chuỗi "null".

### Chính sách nên rõ ràng

- Chỉ chấp nhận các conversion đã công bố.
- Từ chối dữ liệu mơ hồ hoặc mất thông tin.
- Không cắt/tròn số nếu schema yêu cầu integer.
- Không đổi null thành default trừ khi contract nói rõ.
- Báo kiểu đầu vào mong đợi và giá trị nhận được.

Strict parsing giúp lỗi cấu hình xuất hiện ở thời điểm nạp thay vì tạo hành vi bất ngờ sau này.

## 19. Kiểm tra miền giá trị (range validation)

Một giá trị đúng kiểu vẫn có thể không hợp lệ:

- Worker count phải lớn hơn 0 và không vượt giới hạn vận hành.
- Retry count không được âm.
- Port phải thuộc miền protocol cho phép.
- Timeout không được vượt maximum mà API hỗ trợ.
- Buffer size phải đủ lớn nhưng không vượt memory budget.
- Tỷ lệ phải nằm trong miền có ý nghĩa, chẳng hạn từ 0 tới 1.

Range có thể gồm:

- Minimum/maximum inclusive.
- Minimum/maximum exclusive.
- Giá trị hữu hạn.
- Tập bội số hoặc alignment.
- Quan hệ với quota môi trường.

Thông báo lỗi nên nêu miền mong đợi, ví dụ worker count phải từ 1 đến 32, thay vì chỉ báo invalid value.

## 20. Kiểm tra quan hệ giữa nhiều trường

Một cấu hình có thể gồm các trường riêng lẻ đều hợp lệ nhưng kết hợp lại không hợp lệ.

Ví dụ:

- TLS enabled nhưng thiếu certificate/key.
- Retry count lớn hơn 0 nhưng retry delay không được khai báo theo contract.
- Minimum worker lớn hơn maximum worker.
- Cache enabled nhưng cache size bằng 0.
- Read timeout lớn hơn toàn bộ request deadline.
- Chọn mutually exclusive modes cùng lúc.
- Storage mode yêu cầu một path nhưng path lại thiếu.

Đây là **cross-field validation** hoặc semantic validation. Nó cần hiểu ý nghĩa của nhiều trường cùng lúc.

### Ví dụ

~~~text
if tls.enabled:
    require tls.certificate
    require tls.private_key

require workers.minimum <= workers.maximum
require request.timeout >= dependency.timeout
~~~

Các điều kiện thực tế phải theo semantics sản phẩm. Không nên thêm ràng buộc chỉ vì chúng có vẻ hợp lý nếu contract không yêu cầu.

## 21. Kiểm tra tính nhất quán với môi trường

Một cấu hình có thể hợp lệ theo schema nhưng không phù hợp môi trường đang chạy:

- Path đúng cú pháp nhưng không có quyền truy cập.
- Port hợp lệ nhưng đã được process khác sử dụng.
- Device name hợp lệ nhưng thiết bị không có mặt.
- Heap budget hợp lệ riêng lẻ nhưng vượt container memory limit.
- Worker count hợp lệ nhưng vượt CPU quota.
- Certificate tồn tại nhưng đã hết hạn.
- DNS name hợp lệ nhưng không resolve được.

Nên phân biệt:

1. **Static validation:** kiểm tra schema, type, range và quan hệ trường mà không cần thực hiện side effect.
2. **Environment validation:** kiểm tra tài nguyên, quyền và capability của môi trường.
3. **Operational check:** xác minh dependency thực sự hoạt động, thường cần network/I/O và có thể thất bại tạm thời.

Không phải mọi lỗi operational đều là lỗi cú pháp cấu hình.

## 22. Lỗi parse và lỗi validation

Hai nhóm lỗi cần được báo riêng:

| Loại lỗi | Ví dụ | Cách giải thích |
| --- | --- | --- |
| Parse error | YAML/JSON sai cú pháp, duration thiếu đơn vị | Không thể đọc biểu diễn đầu vào |
| Type error | port là list thay vì integer | Giá trị có kiểu không đúng |
| Range error | worker count bằng 0 | Giá trị đúng kiểu nhưng nằm ngoài miền |
| Semantic error | TLS bật nhưng thiếu certificate | Nhiều trường kết hợp không hợp lệ |
| Environment error | File không có quyền đọc | Cấu hình hợp lệ về hình dạng nhưng môi trường không đáp ứng |
| Dependency error | Database không kết nối được | Dependency chưa sẵn sàng hoặc lỗi mạng |

Việc phân loại giúp người vận hành biết nên sửa file, thay giá trị, cấp quyền hay điều tra dịch vụ ngoài.

## 23. Báo nhiều lỗi cùng lúc hay dừng ở lỗi đầu tiên?

Có hai chiến lược:

- **Fail-fast:** dừng ngay khi gặp lỗi đầu tiên.
- **Aggregate validation:** thu thập nhiều lỗi độc lập rồi báo cùng lúc.

Aggregate validation tiện khi người vận hành cần sửa nhiều trường trong một lần. Nhưng không phải lỗi nào cũng có thể tiếp tục kiểm tra an toàn; nếu parse cấu trúc thất bại, các lỗi phía sau có thể chỉ là hệ quả giả.

### Chiến lược kết hợp

- Dừng khi không thể hiểu cấu trúc đầu vào.
- Sau khi parse được, kiểm tra nhiều trường độc lập.
- Chỉ chạy cross-field validation khi các giá trị liên quan đã có kiểu hợp lệ.
- Giới hạn số lỗi được báo để tránh output quá lớn.

## 24. Thiết kế thông báo lỗi cấu hình

Một lỗi hữu ích nên trả lời:

- Trường nào sai?
- Giá trị hoặc kiểu nào được nhận?
- Giá trị mong đợi là gì?
- Lỗi ở file, dòng, key hay nguồn nào?
- Có cách sửa hoặc tài liệu liên quan không?

Ví dụ:

~~~text
Configuration error:
  key: server.port
  source: environment variable APP_SERVER_PORT
  expected: integer from 1 to 65535
  received type: string
  action: provide a valid port number
~~~

Nếu đầu vào chứa secret, không in nguyên giá trị. Có thể hiển thị tên key, source và kiểu dữ liệu nhưng phải redacted nội dung nhạy cảm.

## 25. Không để lỗi cấu hình biến thành lỗi khó hiểu về sau

Nếu cấu hình sai không được phát hiện lúc load, lỗi có thể xuất hiện rất xa nơi nhập:

- Process khởi động thành công nhưng request đầu tiên mới lỗi.
- Worker chỉ thất bại khi nhận loại job đặc biệt.
- Timer overflow sau nhiều giờ.
- Một kết nối chỉ thất bại khi cần TLS handshake.
- Cấu hình cache không hợp lệ gây lỗi khi hệ thống chịu tải.

Nên validate càng sớm càng tốt, trước khi mở cổng, nhận request hoặc tạo side effect quan trọng. Tuy nhiên, environment check có thể cần chạy sau khi OS resource được khởi tạo; cần thiết kế startup phases rõ ràng.

## 26. Fail-fast và safe fallback

Không phải mọi cấu hình sai đều cần cùng một cách xử lý:

- **Fail-fast:** dừng khởi động nếu cấu hình bắt buộc hoặc security-critical không hợp lệ.
- **Safe fallback:** dùng giá trị dự phòng đã được định nghĩa và an toàn nếu tùy chọn không bắt buộc bị thiếu hoặc không được hỗ trợ.
- **Disable feature:** tắt một chức năng tùy chọn khi dependency không có, nếu sản phẩm cho phép.
- **Degraded mode:** tiếp tục với năng lực hạn chế và công bố trạng thái rõ ràng.

Không nên dùng fallback để che giấu lỗi ở các trường như authentication, authorization, encryption hoặc data destination. Một default yếu có thể biến lỗi cấu hình thành lỗ hổng bảo mật.

## 27. Cấu hình bảo mật và secret

Secret có thể gồm:

- Password.
- API token.
- Private key.
- Database credential.
- Signing key.
- Certificate material.
- Connection string chứa credential.

Nguyên tắc:

- Không hard-code secret trong source hoặc image nếu có thể tránh.
- Không ghi secret vào log, error message, trace hoặc crash dump không được bảo vệ.
- Dùng secret manager hoặc cơ chế cấp phát được nền tảng hỗ trợ.
- Giới hạn quyền đọc secret theo least privilege.
- Không đưa secret vào command line nếu process list hoặc diagnostic có thể lộ.
- Có quy trình rotation và thu hồi.
- Redact theo key/path và loại dữ liệu, không chỉ theo tên biến đơn lẻ.

Validation có thể kiểm tra secret có được cung cấp và có hình dạng phù hợp, nhưng không nên in giá trị để giải thích lỗi.

## 28. Environment variables và quy ước tên

Environment variable thường là chuỗi. Vì vậy, cần parse theo schema của ứng dụng:

- Tên biến có prefix hoặc namespace rõ.
- Quy tắc ánh xạ tên biến sang key có tài liệu.
- Boolean, duration, list và số có format xác định.
- Phân biệt biến không tồn tại với biến có giá trị rỗng.
- Không giả định mọi môi trường dùng cùng giới hạn độ dài hoặc encoding.

Ví dụ:

~~~text
APP_SERVER_PORT=8080
APP_SERVER_TLS_ENABLED=true
APP_WORKERS=8
APP_READ_TIMEOUT=2500ms
~~~

Các giá trị trên cần được parse và validate theo contract; không dùng trực tiếp chuỗi từ environment như giá trị đã có kiểu.

## 29. Command-line arguments và cấu hình file

Command-line arguments thường có ưu tiên cao trong một số ứng dụng, nhưng không phải quy tắc phổ quát.

Khi phối hợp với file:

- Xác định precedence.
- Cho phép override có chủ đích.
- Hiển thị effective configuration an toàn.
- Không in secret.
- Ghi lại nguồn gốc của từng giá trị nếu cần.
- Tránh để cùng một key được diễn giải khác nhau giữa CLI và file parser.

Nếu CLI nhận duration theo một cú pháp còn file dùng cú pháp khác, cần chuyển cả hai về cùng typed representation trước khi merge.

## 30. Configuration snapshot và tính nhất quán khi sử dụng

Sau khi load và validate, chương trình có thể tạo một **configuration snapshot** bất biến cho các thành phần sử dụng.

Lợi ích:

- Các component nhìn thấy cùng một bộ giá trị.
- Tránh một request đọc nửa cấu hình cũ, nửa cấu hình mới.
- Dễ ghi nhận version/config revision.
- Dễ kiểm thử và rollback.
- Phân tách giai đoạn parse/validate với giai đoạn sử dụng.

Nếu cấu hình được cập nhật, có thể tạo snapshot mới rồi chuyển reference một cách nguyên tử. Request đang chạy có thể tiếp tục dùng snapshot cũ theo contract.

## 31. Hot reload và dynamic configuration

Hot reload cho phép thay đổi một số cấu hình khi process đang chạy. Nhưng không phải trường nào cũng an toàn để thay đổi:

- Log level có thể thay đổi ngay.
- Feature flag có thể cập nhật nếu code hỗ trợ.
- Connection pool size có thể thay đổi theo quy trình.
- Listen address hoặc port có thể cần mở socket mới và chuyển traffic.
- Memory layout, worker model hoặc security identity có thể cần restart.

### Quy trình reload an toàn

1. Nhận bản cấu hình mới.
2. Parse và validate toàn bộ snapshot.
3. Kiểm tra cross-field và environment capability.
4. Chuẩn bị tài nguyên mới nếu cần.
5. Publish snapshot mới tại một điểm đồng bộ.
6. Chuyển component theo contract.
7. Thu hồi tài nguyên cũ sau khi không còn consumer.
8. Nếu bước chuẩn bị thất bại, giữ snapshot cũ.

Không ghi đè từng field trực tiếp trong khi nhiều thread đang đọc nếu điều đó tạo trạng thái hỗn hợp.

## 32. Cấu hình immutable và mutable

Có thể phân loại:

- **Startup-only configuration:** chỉ đọc khi khởi động, ví dụ virtual memory layout hoặc listener bind address trong thiết kế đơn giản.
- **Reloadable configuration:** có thể thay đổi theo snapshot, ví dụ log level hoặc một số feature flag.
- **Dynamic operational state:** trạng thái thay đổi liên tục do runtime, không nhất thiết là configuration, ví dụ số request in-flight hoặc queue depth.

Không nên nhầm metric/state runtime với cấu hình. Việc một giá trị thay đổi được không có nghĩa nó nên được quản lý qua configuration service.

## 33. Schema versioning và migration cấu hình

Schema cấu hình có thể thay đổi theo phiên bản:

- Đổi tên key.
- Đổi kiểu dữ liệu.
- Thay đổi default.
- Tách một trường thành nhiều trường.
- Thêm required field.
- Loại bỏ option cũ.

Một ứng dụng nâng cấp có thể gặp file cấu hình cũ. Cần quyết định:

- Có hỗ trợ đọc schema cũ không?
- Có migration tự động không?
- Có cảnh báo deprecated key không?
- Có từ chối key không biết không?
- Có giữ nguyên ý nghĩa sau migration không?

Migration cần bảo toàn semantics, không chỉ đổi tên key. Ví dụ đổi đơn vị timeout từ giây sang millisecond mà không đổi giá trị số sẽ làm hành vi thay đổi rất lớn.

## 34. Unknown fields và typo

Nếu parser âm thầm bỏ qua key không biết, lỗi gõ nhầm có thể bị che giấu:

~~~text
server.read_timout = 5s
~~~

Nếu key đúng là read_timeout, chương trình có thể dùng default và không ai biết cấu hình mong muốn chưa được áp dụng.

Các chính sách:

- **Strict:** từ chối key không biết.
- **Warn:** chấp nhận nhưng cảnh báo.
- **Permissive:** bỏ qua key không biết để hỗ trợ forward compatibility.

Chọn policy theo loại cấu hình. Với security-critical hoặc operational settings, strict validation thường giúp tránh cấu hình bị bỏ qua âm thầm. Với format mở rộng bởi plugin, có thể cần namespace hoặc extension mechanism.

## 35. Duplicate keys và merge ambiguity

Một file có thể vô tình chứa cùng một key nhiều lần. Parser có thể:

- Lấy giá trị đầu tiên.
- Lấy giá trị cuối cùng.
- Báo lỗi.
- Merge theo quy tắc riêng.

Nếu các parser khác nhau chọn quy tắc khác nhau, cùng một file có thể tạo effective configuration khác nhau.

Với cấu hình quan trọng, nên từ chối duplicate key hoặc định nghĩa rõ behavior. Đừng dựa vào thứ tự file nếu contract không nói rõ.

## 36. Cấu hình và locale/encoding

Config dành cho máy nên có format ổn định:

- Encoding xác định, thường là UTF-8 nếu định dạng hỗ trợ.
- Decimal separator không phụ thuộc locale.
- Quy tắc timezone rõ ràng.
- Boolean và enum có biểu diễn nhất quán.
- Không dùng tên tháng/ngày theo ngôn ngữ hiển thị làm dữ liệu máy.

Ví dụ, chuỗi 1,5 có thể là số một phẩy năm ở locale này nhưng bị hiểu là một nghìn năm trăm hoặc lỗi ở locale khác. Dùng format invariant giúp tránh khác biệt môi trường.

## 37. Kiểm thử cấu hình

Nên kiểm thử theo nhiều nhóm:

### Valid configuration

- Cấu hình tối thiểu.
- Cấu hình đầy đủ.
- Giá trị biên hợp lệ.
- Nhiều nguồn override theo precedence.

### Invalid configuration

- Sai cú pháp.
- Sai kiểu.
- Thiếu trường bắt buộc.
- Null/empty không được phép.
- Ngoài range.
- Enum không biết.
- Cross-field conflict.
- Duplicate/unknown key.

### Environment failure

- File không có quyền đọc.
- Port đã được sử dụng.
- Memory/CPU quota không đủ.
- Dependency không sẵn sàng.
- Certificate hết hạn hoặc không hợp lệ.

### Reload/migration

- Reload hợp lệ.
- Reload không hợp lệ phải giữ snapshot cũ.
- Migration schema cũ.
- Rollback sau khi chuẩn bị tài nguyên mới thất bại.

## 38. Ví dụ tổng hợp: cấu hình một service

Giả sử service có các tùy chọn:

~~~text
server:
    host: "0.0.0.0"
    port: "8080"
    tls:
        enabled: true
        certificate: "/etc/service/server.crt"
        private_key: "<secret reference>"

workers:
    minimum: "2"
    maximum: "8"

request:
    timeout: "3s"
    max_body_size: "8MiB"
~~~

Một pipeline cấu hình có thể:

1. Parse file và environment variables.
2. Merge theo precedence đã công bố.
3. Chuyển port/minimum/maximum thành integer.
4. Parse timeout thành duration và body size thành byte count.
5. Kiểm tra port trong range, worker count dương và minimum không vượt maximum.
6. Nếu TLS enabled, kiểm tra certificate/private key được khai báo và có thể đọc.
7. Kiểm tra max body size phù hợp memory budget.
8. Tạo immutable config snapshot.
9. Khởi tạo listener, TLS context và worker pool.
10. Nếu bước bắt buộc thất bại, dừng startup với lỗi có key/source rõ ràng và không lộ secret.

Các chuỗi trong ví dụ chỉ là representation từ nguồn; component không nên dùng chúng như giá trị typed trước khi parse.

## 39. Quy trình chẩn đoán lỗi cấu hình

1. **Xác định key:** trường nào gây lỗi?
2. **Xác định nguồn:** default, file, environment, CLI hay remote config?
3. **Kiểm tra parse:** file/format có hợp lệ không?
4. **Kiểm tra type:** giá trị đã chuyển thành đúng kiểu chưa?
5. **Kiểm tra range:** giá trị có trong miền cho phép không?
6. **Kiểm tra semantics:** các trường có mâu thuẫn không?
7. **Kiểm tra environment:** quyền, path, port, device, quota và dependency có đáp ứng không?
8. **Kiểm tra precedence:** giá trị nào thắng khi nhiều nguồn cùng khai báo?
9. **Kiểm tra version:** schema/runtime có hiểu key và feature này không?
10. **Kiểm tra redaction:** log/error có vô tình chứa secret không?
11. **Kiểm tra lifecycle:** cấu hình được dùng lúc startup hay reload? Snapshot nào đang có hiệu lực?
12. **Khôi phục:** sửa nguồn, validate lại và publish snapshot mới theo quy trình an toàn.

## 40. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Parse thành công nghĩa cấu hình hợp lệ.» | Giá trị còn phải đúng kiểu, range, semantics và environment. |
| «Mọi giá trị cấu hình đều là string.» | Nguồn có thể là text, nhưng ứng dụng cần typed representation. |
| «Chuỗi false luôn được hiểu là boolean false.» | Cần parser và format boolean được định nghĩa; truthiness có thể cho kết quả khác. |
| «Missing, null và empty là như nhau.» | Ba trạng thái có thể có semantics khác nhau. |
| «Default luôn giúp hệ thống an toàn hơn.» | Default có thể che lỗi hoặc chọn endpoint/quyền không mong muốn. |
| «Giá trị đúng kiểu thì không cần kiểm tra nữa.» | Range và cross-field validation vẫn cần thiết. |
| «Path hợp lệ về cú pháp là file dùng được.» | Còn tồn tại, quyền truy cập, loại tài nguyên và race tại thời điểm sử dụng. |
| «Port parse thành integer là đủ.» | Cần kiểm tra range, quyền bind và xung đột port. |
| «Unknown key có thể luôn bị bỏ qua.» | Typo có thể khiến setting quan trọng không được áp dụng. |
| «Reload từng field một là an toàn.» | Consumer có thể nhìn thấy cấu hình hỗn hợp; nên publish snapshot nhất quán. |
| «Lỗi cấu hình có thể log nguyên giá trị để dễ debug.» | Secret và dữ liệu nhạy cảm phải được redacted. |
| «Mọi lỗi kết nối dependency là parse error.» | Cú pháp, validation, environment và operational failure là các nhóm khác nhau. |

## 41. Tự kiểm tra

**Câu 1.** Parsing khác validation ở điểm nào?

**Câu 2.** Vì sao số 90000 có thể parse thành integer nhưng vẫn không hợp lệ làm port?

**Câu 3.** Missing, null và empty có thể mang ý nghĩa khác nhau như thế nào?

**Câu 4.** Vì sao không nên dùng truthiness để parse boolean từ environment variable?

**Câu 5.** Cross-field validation phát hiện loại lỗi nào?

**Câu 6.** Vì sao path parse thành công vẫn có thể không sử dụng được?

**Câu 7.** Khi nhiều nguồn cấu hình cùng đặt một key, cần định nghĩa điều gì?

**Câu 8.** Vì sao hot reload nên publish một configuration snapshot?

**Câu 9.** Khi cấu hình TLS bật nhưng thiếu certificate, nên xử lý thế nào?

**Câu 10.** Vì sao không nên in nguyên giá trị secret trong thông báo lỗi?

### Gợi ý đáp án

1. Parsing chuyển biểu diễn thành cấu trúc/giá trị; validation kiểm tra giá trị có đáp ứng quy tắc kiểu, range, semantics và môi trường không.
2. Vì integer parse thành công chỉ xác nhận kiểu; port còn có miền hợp lệ theo protocol.
3. Missing có thể dùng default hoặc báo thiếu; null có thể biểu thị xóa/không có; empty là giá trị rỗng được cung cấp. Contract phải quy định riêng.
4. Vì chuỗi không rỗng như "false" thường vẫn truthy; cần parser boolean có tập giá trị rõ ràng.
5. Mâu thuẫn hoặc phụ thuộc giữa nhiều trường, ví dụ TLS enabled nhưng thiếu certificate hoặc minimum worker lớn hơn maximum.
6. File có thể không tồn tại, không có quyền, trỏ sai loại tài nguyên hoặc bị thay đổi trước lúc mở.
7. Precedence, merge semantics, cách xử lý null/list/map và nguồn gốc của effective value.
8. Để mọi consumer nhìn thấy một bộ cấu hình nhất quán, tránh trạng thái nửa cũ nửa mới và hỗ trợ rollback.
9. Fail-fast nếu TLS là yêu cầu bắt buộc; báo rõ key bị thiếu nhưng không lộ private key/secret.
10. Vì log có thể được lưu/chia sẻ rộng; secret lộ ra có thể bị dùng trái phép. Chỉ ghi key/source và redacted status.

## 42. Ghi nhớ

Khi thiết kế hoặc chẩn đoán cấu hình, hãy hỏi:

1. **Giá trị được parse thành kiểu nào?** String, boolean, integer, duration, byte size, enum, path hay cấu trúc?
2. **Trạng thái đầu vào là gì?** Missing, null, empty hay giá trị được cung cấp?
3. **Giá trị có nằm trong range không?** Có overflow, đơn vị sai hoặc precision không phù hợp không?
4. **Các trường có nhất quán với nhau không?** TLS, timeout, worker range, dependency và feature có mâu thuẫn không?
5. **Nguồn nào quyết định giá trị cuối?** Default, file, environment, CLI hay config service?
6. **Môi trường có đáp ứng không?** Quyền, path, port, device, quota và dependency?
7. **Lỗi có an toàn để hiển thị không?** Có vị trí, key, expected type và source nhưng đã redacted secret chưa?
8. **Cấu hình được áp dụng nhất quán thế nào?** Startup snapshot, hot reload, versioning và rollback có rõ không?

Cấu hình cần được parse thành typed value, kiểm tra kiểu, miền giá trị, quan hệ giữa các trường và điều kiện môi trường trước khi sử dụng. Missing, null và empty phải có semantics riêng; default chỉ nên dùng khi an toàn và được công bố. Nhiều nguồn cấu hình cần precedence/merge rule rõ ràng. Hot reload nên tạo và validate snapshot mới rồi publish nhất quán; lỗi cần chỉ ra key, source và nguyên nhân mà không lộ secret.

Đối với **runtime của chương trình và phần mềm nói chung**, kiểm tra cấu hình sớm và có kiểu giúp ngăn lỗi vận hành xuất hiện muộn, bảo vệ ranh giới tài nguyên, duy trì hành vi nhất quán giữa môi trường và hỗ trợ chẩn đoán an toàn khi cấu hình sai.
