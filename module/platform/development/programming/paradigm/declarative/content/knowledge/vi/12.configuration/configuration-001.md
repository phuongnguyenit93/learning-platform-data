# Phân biệt dữ liệu cấu hình, đặc tả hành vi và chương trình thực thi

Một hệ thống phần mềm thường nhận nhiều loại đầu vào: giá trị cấu hình, quy tắc nghiệp vụ, đặc tả trạng thái mong muốn và chương trình điều khiển. Các loại đầu vào này có thể cùng nằm trong YAML, JSON, file properties hoặc mã nguồn, nhưng hình thức lưu trữ giống nhau không có nghĩa chúng có cùng vai trò.

**Dữ liệu cấu hình** cung cấp giá trị để điều chỉnh một chương trình đã có. **Đặc tả hành vi** mô tả điều kiện, quy tắc hoặc trạng thái mà hệ thống phải đáp ứng. **Chương trình thực thi** mô tả các phép tính và thao tác mà runtime sẽ thực hiện để tạo ra kết quả. Ranh giới giữa chúng có thể chồng lấn: một đặc tả hành vi cũng cần engine để thực thi, còn cấu hình có thể chứa biểu thức hoặc DSL. Điều quan trọng là xác định rõ ai đọc dữ liệu, ai diễn giải quy tắc và thành phần nào chịu trách nhiệm tạo tác dụng phụ.

Trong lập trình khai báo, sự phân biệt này giúp tránh biến một file cấu hình thành nơi chứa logic khó kiểm soát, đồng thời tránh nhầm lẫn giữa việc nêu trạng thái cần đạt và việc chỉ định từng bước để đạt trạng thái đó.

## 1. Ba loại đầu vào có mục đích khác nhau

### Dữ liệu cấu hình (configuration data)

Dữ liệu cấu hình là tập hợp các giá trị mà chương trình hoặc dịch vụ đọc để điều chỉnh cách hoạt động. Nó thường trả lời câu hỏi:

- Dùng endpoint nào?
- Giới hạn timeout là bao nhiêu?
- Có bật tính năng này không?
- Kết nối đến dịch vụ nào?
- Số lần retry tối đa là bao nhiêu?
- Mức log nào được bật?

Ví dụ:

~~~yaml
service:
  name: order-api
  port: 8080
  requestTimeout: 3s
  maxRetries: 2
  logging:
    level: INFO
~~~

File này cung cấp các giá trị. Bản thân nó không định nghĩa thuật toán retry, cách xử lý request hay cách ghi log. Chương trình đã triển khai các hành vi đó; cấu hình chỉ điều chỉnh tham số.

### Đặc tả hành vi (behavior specification)

Đặc tả hành vi mô tả điều hệ thống phải thỏa mãn hoặc kết quả mà engine cần tạo ra. Nó thường trả lời:

- Trạng thái nào được coi là đúng?
- Những điều kiện nào phải luôn được giữ?
- Khi có nhiều lựa chọn, tiêu chí nào được ưu tiên?
- Tài nguyên cần có những thuộc tính nào?
- Một yêu cầu có hợp lệ theo chính sách không?

Ví dụ:

~~~yaml
workload:
  replicas: 3
  selector:
    app: order-api
  availability:
    minimumReady: 2
  policy:
    imageMustBePinned: true
~~~

Đặc tả nói workload cần ba bản sao, ít nhất hai bản sẵn sàng và image phải được pin theo một phiên bản cụ thể. Controller hoặc policy engine cần diễn giải các yêu cầu này, quan sát trạng thái thực tế rồi hành động hoặc báo lỗi để đáp ứng chúng.

Một số field như replicas cũng có thể được gọi là configuration trong thực tế. Cách phân loại phụ thuộc vai trò: nếu chỉ là giá trị đầu vào cho ứng dụng, đó là config data; nếu nó là một phần của hợp đồng trạng thái mong muốn mà controller liên tục duy trì, nó đang tham gia vào behavior/desired-state specification.

### Chương trình thực thi (executable program)

Chương trình thực thi mô tả các phép tính hoặc thao tác theo một mô hình điều khiển cụ thể. Nó thường trả lời:

- Thực hiện bước nào trước?
- Điều kiện nào dẫn đến nhánh nào?
- Lặp qua dữ liệu ra sao?
- Gọi API hoặc ghi dữ liệu ở thời điểm nào?
- Xử lý lỗi và khôi phục như thế nào?

Ví dụ:

~~~java
for (int attempt = 1; attempt <= maxRetries + 1; attempt++) {
    try {
        return client.send(request);
    } catch (TransientException ex) {
        if (attempt == maxRetries + 1) {
            throw ex;
        }
        backoff(attempt);
    }
}
throw new IllegalStateException("unreachable");
~~~

Đoạn mã mô tả thứ tự thử gửi request, bắt lỗi, kiểm tra số lần thử và chờ trước lần tiếp theo. maxRetries có thể đến từ dữ liệu cấu hình; thuật toán retry nằm trong chương trình.

## 2. Bảng so sánh ba khái niệm

| Khía cạnh | Dữ liệu cấu hình | Đặc tả hành vi | Chương trình thực thi |
|---|---|---|---|
| Mục đích | Cung cấp giá trị điều chỉnh | Nêu điều kiện hoặc trạng thái cần đáp ứng | Mô tả phép tính và thao tác |
| Câu hỏi chính | Dùng giá trị nào? | Hệ thống phải thỏa điều gì? | Thực hiện bằng những bước nào? |
| Nội dung thường gặp | Tham số, cờ, endpoint, ngưỡng | Invariant, policy, constraint, desired state | Hàm, biểu thức điều khiển, vòng lặp, lời gọi |
| Thành phần diễn giải | Config loader và ứng dụng | Rule engine, solver, controller hoặc policy engine | Runtime/interpreter/compiler |
| Tác động trực tiếp | Thường gián tiếp qua ứng dụng | Tùy engine; có thể dẫn đến thay đổi trạng thái | Có thể trực tiếp tạo tác dụng phụ |
| Thay đổi điển hình | Đổi timeout hoặc endpoint | Đổi điều kiện hợp lệ hoặc trạng thái mục tiêu | Đổi thuật toán hoặc trình tự xử lý |
| Kiểm thử | Schema, giá trị, môi trường, precedence | Tính đúng của quy tắc và kết quả suy ra | Logic, nhánh, lỗi, tác dụng phụ |

Không nên phân loại chỉ dựa trên đuôi file. YAML có thể chứa config data, desired state hoặc DSL. JSON có thể là dữ liệu thuần, một policy document hoặc một chương trình cho interpreter. Vai trò được quyết định bởi schema, ngữ nghĩa và thành phần tiêu thụ.

## 3. Một yêu cầu được biểu diễn theo ba cách

Giả sử dịch vụ cần gửi request đến một API bên ngoài, chỉ thử lại lỗi tạm thời và không vượt quá thời gian xử lý cho phép.

### Dưới dạng dữ liệu cấu hình

~~~yaml
client:
  endpoint: https://api.example.test
  timeout: 2s
  maxAttempts: 3
  retryOn:
    - CONNECTION_RESET
    - TEMPORARY_UNAVAILABLE
~~~

Các giá trị cho biết endpoint, timeout, tổng số lần gửi tối đa và nhóm lỗi được phép retry. Chương trình phải định nghĩa cách áp dụng chúng. Ví dụ, config loader có thể kiểm tra maxAttempts lớn hơn 0 và timeout lớn hơn 0.

### Dưới dạng đặc tả hành vi

~~~text
RequestPolicy:
    endpoint phải là endpoint đã được cho phép
    mỗi request phải hoàn tất trong giới hạn thời gian
    chỉ lỗi tạm thời mới được retry
    tổng số lần gửi không vượt quá 3
    request có kết quả cuối cùng là success hoặc failure
~~~

Đặc tả mô tả các điều kiện mà hành vi phải tuân theo. Policy engine hoặc một thành phần thực thi có thể xác nhận cấu hình có hợp lệ hay không, hoặc tạo ra một kế hoạch đáp ứng các điều kiện.

### Dưới dạng chương trình thực thi

~~~java
Response sendWithPolicy(Request request, ClientPolicy policy) {
    for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
        try {
            return httpClient.send(
                request,
                policy.endpoint(),
                policy.timeout()
            );
        } catch (Exception ex) {
            if (!policy.isRetryable(ex)
                    || attempt == policy.maxAttempts()) {
                throw ex;
            }
            sleep(policy.backoffFor(attempt));
        }
    }
    throw new IllegalStateException("unreachable");
}
~~~

Chương trình quyết định trình tự gửi, phân loại lỗi, chờ và dừng. Nó đọc dữ liệu cấu hình để lấy tham số, đồng thời phải được triển khai sao cho tuân thủ đặc tả hành vi.

Ba hình thức có thể cùng tồn tại:

~~~text
Configuration data ------> Runtime parameters
                                  |
Behavior specification -> Validation / policy
                                  |
Executable program -----> Execution and side effects
                                  |
                                  v
                            Observable result
~~~

Đặc tả có thể kiểm tra chương trình hoặc cấu hình; chương trình sử dụng config; runtime kết hợp các phần để tạo hành vi cuối cùng.

## 4. Dữ liệu cấu hình cần có schema và kiểu rõ ràng

Config thường được đọc từ file, biến môi trường, command-line argument, secret store hoặc service discovery. Nếu chỉ đọc mọi giá trị thành chuỗi rồi chuyển đổi tùy tiện, lỗi có thể chỉ xuất hiện khi một nhánh ít dùng được chạy.

Một schema cấu hình nên mô tả:

- Tên field và kiểu dữ liệu.
- Field bắt buộc hay tùy chọn.
- Giá trị mặc định.
- Miền giá trị hoặc pattern hợp lệ.
- Quan hệ giữa các field.
- Phiên bản schema.
- Cách xử lý field không được nhận diện.
- Field nhạy cảm và nguồn lấy secret.

Ví dụ schema giản lược:

~~~yaml
type: object
required:
  - endpoint
  - timeout
properties:
  endpoint:
    type: string
    format: uri
  timeout:
    type: string
    pattern: "^[1-9][0-9]*(ms|s)$"
  maxRetries:
    type: integer
    minimum: 0
    maximum: 5
additionalProperties: false
~~~

Schema giúp phát hiện cấu hình sai trước khi ứng dụng sử dụng. Tuy nhiên, schema thường chỉ kiểm tra cấu trúc và một phần điều kiện; nó không thay thế validation nghiệp vụ như “endpoint phải thuộc allowlist của môi trường”.

### Các tầng validation

| Tầng | Ví dụ |
|---|---|
| Parsing | YAML/JSON có cú pháp hợp lệ |
| Schema/type | maxRetries là integer |
| Range/format | Timeout lớn hơn 0, endpoint đúng định dạng |
| Cross-field | minReplicas không lớn hơn maxReplicas |
| Environment/policy | Endpoint production phải dùng miền tên được phép |
| Runtime capability | Driver hoặc phiên bản dịch vụ có hỗ trợ tính năng được bật |

Thông báo lỗi nên chỉ rõ đường dẫn field, giá trị không hợp lệ và điều kiện mong đợi. Ví dụ client.maxRetries: expected integer in range 0..5 hữu ích hơn thông báo chung “invalid config”.

## 5. Đặc tả hành vi cần biểu diễn được quan hệ và bất biến

Dữ liệu cấu hình thường chứa giá trị rời rạc. Đặc tả hành vi thường cần mô tả quan hệ giữa nhiều giá trị.

Ví dụ:

~~~text
minReplicas <= replicas
replicas <= maxReplicas
readyReplicas >= minimumReady
imageDigest phải được xác định
mọi endpoint phải thuộc allowlist
~~~

Các điều kiện này có thể được kiểm tra bằng validator, policy engine hoặc constraint solver. Nếu một điều kiện không thỏa, hệ thống có thể từ chối cấu hình, báo trạng thái không đạt hoặc tìm một giá trị khác nếu mô hình cho phép.

### Invariant và policy

Invariant là điều kiện phải luôn đúng trong trạng thái được quản lý. Ví dụ, số kết nối đang mở không vượt quá giới hạn; một tài khoản không thể vừa bị khóa vừa được đánh dấu đang hoạt động theo cùng một trạng thái nghiệp vụ.

Policy là quy tắc quyết định điều gì được phép hoặc bị cấm. Ví dụ, chỉ image từ registry được tin cậy mới được triển khai. Policy có thể được đánh giá khi tạo yêu cầu, khi cập nhật tài nguyên hoặc liên tục trong quá trình vận hành.

Đặc tả hành vi thường cần xác định:

- Phạm vi đối tượng áp dụng.
- Điều kiện tiền đề.
- Điều kiện phải thỏa.
- Cách xử lý khi không thỏa.
- Thời điểm và nguồn dữ liệu dùng để đánh giá.
- Cách xử lý khi dữ liệu chưa biết.

Nếu không xác định cách xử lý unknown, một policy có thể vô tình cho phép hoặc từ chối quá mức khi dữ liệu thiếu.

## 6. Cấu hình và desired state: khác nhau ở vòng đời

Một tham số cấu hình thường được đọc khi ứng dụng khởi động hoặc khi cấu hình được reload. Sau đó, ứng dụng sử dụng giá trị đó trong các thao tác.

Desired state thường được một controller duy trì liên tục:

1. Đọc đặc tả trạng thái mục tiêu.
2. Đọc trạng thái hiện tại.
3. Tính chênh lệch.
4. Áp dụng thay đổi.
5. Quan sát lại và lặp.

Ví dụ, logLevel: INFO có thể là config data được logger đọc khi khởi động. Ngược lại, replicas: 3 trong một resource được controller quản lý là desired state: nếu số pod thực tế giảm còn 2, controller có thể tạo thêm một pod.

Không phải mọi field trong desired-state document đều cần controller sửa trực tiếp. Một field có thể là policy để xác thực, giới hạn hoặc chỉ dùng làm đầu vào tính toán. Cần xác định thành phần nào chịu trách nhiệm thực hiện từng yêu cầu.

### Cấu hình tĩnh và cấu hình động

| Kiểu | Đặc điểm | Điều cần chú ý |
|---|---|---|
| Tĩnh lúc khởi động | Đọc một lần khi process bắt đầu | Thay đổi thường cần restart |
| Reload động | Đọc lại khi file hoặc nguồn cấu hình đổi | Cần đồng bộ và xử lý lỗi reload |
| Truy vấn theo request | Lấy giá trị tại thời điểm xử lý | Độ trễ, tính nhất quán và lỗi nguồn |
| Desired state reconciliation | Theo dõi thay đổi và liên tục hội tụ | Cần idempotency, retry và ownership |

Chọn vòng đời theo nhu cầu. Một timeout ít thay đổi có thể chỉ cần đọc lúc khởi động; một policy có thể cần cập nhật động; một workload cần controller duy trì trạng thái qua thời gian.

## 7. Nhiều nguồn cấu hình và quy tắc precedence

Ứng dụng thường nhận cấu hình từ nhiều lớp:

~~~text
Default values
      |
      v
Configuration file
      |
      v
Environment-specific file
      |
      v
Environment variables
      |
      v
Command-line arguments
      |
      v
Effective configuration
~~~

Thứ tự trên chỉ là một ví dụ; framework và ứng dụng có thể quy định precedence khác nhau. Điều quan trọng là phải có quy tắc rõ ràng, có thể quan sát và kiểm thử.

Ví dụ:

~~~yaml
# defaults
http:
  timeout: 2s
  maxConnections: 100
~~~

~~~yaml
# production override
http:
  timeout: 1s
~~~

Nếu cơ chế merge là theo key, cấu hình hiệu lực có thể là timeout = 1s và maxConnections = 100. Nhưng nếu một công cụ thay thế toàn bộ object http, maxConnections có thể bị mất. Không nên giả định mọi loader đều merge theo cùng một quy tắc.

### Quy tắc precedence cần được công bố

- Nguồn nào có ưu tiên cao hơn?
- Merge theo field, theo object hay thay thế toàn bộ?
- List được nối, thay thế hay hợp nhất theo khóa?
- Giá trị null có nghĩa xóa, đặt null hay không ghi đè?
- Field không được nhận diện sẽ bị bỏ qua hay gây lỗi?
- Có lưu lại effective configuration để chẩn đoán không?

Nếu hai nguồn cùng đặt một giá trị khác nhau, hệ thống nên có quy tắc quyết định rõ ràng thay vì dựa vào thứ tự nạp file không được tài liệu hóa.

### Tránh cấu hình hiệu lực khó tái hiện

Một lỗi phổ biến là chỉ lưu file cấu hình gốc mà không lưu thông tin về các override. Khi sự cố xảy ra, nhóm vận hành không biết process đã dùng giá trị nào.

Có thể ghi nhận:

- Phiên bản hoặc hash của từng nguồn cấu hình.
- Environment và profile đang hoạt động.
- Nguồn đã thắng precedence cho từng field quan trọng.
- Thời điểm reload và kết quả validation.
- Phiên bản schema/configuration.

Không ghi secret nguyên văn vào log hoặc snapshot cấu hình hiệu lực.

## 8. Cấu hình có thể trở thành ngôn ngữ lập trình

Một file cấu hình ban đầu có thể chỉ chứa giá trị:

~~~yaml
timeout: 3s
retries: 2
~~~

Sau đó, hệ thống thêm biểu thức:

~~~yaml
retry:
  when: "status == 503 || error == CONNECTION_RESET"
  delay: "min(1000ms * attempt, 5000ms)"
~~~

Khi có biểu thức, biến, hàm, điều kiện và khả năng lồng nhau, file này đã tiến gần tới DSL. Nó cần parser, type checking, giới hạn hàm và quy tắc đánh giá biểu thức.

Nếu cấu hình cho phép gọi hàm tùy ý, vòng lặp không giới hạn, truy cập file hoặc mạng, nó có thể trở thành một chương trình thực thi đầy đủ. Khi đó, việc gọi nó là “chỉ là config” không làm giảm rủi ro.

### Các mức biểu đạt

| Mức | Nội dung | Cách kiểm soát |
|---|---|---|
| Giá trị thuần | Số, chuỗi, boolean, danh sách | Schema và range validation |
| Cấu trúc có kiểu | Object lồng nhau, map, enum | Schema, default và versioning |
| Quy tắc khai báo | Điều kiện, constraint, policy | Parser, semantic validation và policy engine |
| DSL có biểu thức | Hàm, toán tử, tham chiếu biến | Type checking, giới hạn ngôn ngữ và sandbox |
| Script thực thi | Control flow, function call, I/O | Quy trình quản lý mã, quyền thực thi và kiểm thử như chương trình |

Không có ranh giới tuyệt đối giữa DSL và chương trình. Một DSL có thể Turing-complete; một cấu hình đơn giản cũng có thể kích hoạt hành động mạnh. Phải đánh giá theo khả năng thực tế và quyền mà runtime cấp cho nó.

### Vì sao không nên nhúng script tùy ý vào config?

Script tùy ý có thể:

- Đọc biến môi trường hoặc file nhạy cảm.
- Gọi mạng đến endpoint không được phép.
- Tạo process hoặc thay đổi trạng thái bên ngoài.
- Chạy quá lâu hoặc tiêu thụ tài nguyên không giới hạn.
- Phụ thuộc vào thư viện hoặc phiên bản runtime không được kiểm soát.

Nếu thực sự cần script, hãy quản lý nó như mã nguồn: review, versioning, kiểm thử, phân quyền và giới hạn thực thi. Nếu chỉ cần điều kiện nghiệp vụ, một DSL nhỏ có tập toán tử và hàm cho phép rõ ràng thường dễ kiểm soát hơn.

## 9. Cấu hình và chương trình cần được quản lý phiên bản khác nhau như thế nào?

Cấu hình thường thay đổi theo môi trường hoặc nhu cầu vận hành; chương trình thường thay đổi theo phiên bản phần mềm. Tuy nhiên, cả hai đều cần lịch sử và khả năng tái hiện.

Một số nguyên tắc:

- Lưu config không nhạy cảm trong hệ thống version control phù hợp.
- Tách secret khỏi cấu hình thông thường; tham chiếu secret qua secret manager hoặc cơ chế cấp phát an toàn.
- Gắn phiên bản schema để biết cấu hình thuộc hợp đồng nào.
- Có migration hoặc compatibility rule khi đổi tên, kiểu hoặc ý nghĩa field.
- Ghi nhận version của chương trình đã tiêu thụ cấu hình.
- Không để một cấu hình cũ âm thầm mang ý nghĩa khác sau khi nâng cấp.

### Schema evolution

Giả sử phiên bản đầu dùng:

~~~yaml
retries: 3
~~~

Phiên bản sau đổi thành:

~~~yaml
retry:
  maxAttempts: 3
~~~

Ứng dụng cần quyết định:

- Có hỗ trợ cả hai dạng trong giai đoạn chuyển tiếp không?
- Nếu cả hai cùng tồn tại, field nào có ưu tiên?
- Khi nào field cũ bị loại bỏ?
- Cấu hình được migrate tự động hay cần người vận hành cập nhật?
- Làm sao phát hiện file cấu hình chưa tương thích trước khi deploy?

Một migration có kiểm soát tránh việc cùng một field bị hiểu khác nhau giữa các phiên bản ứng dụng.

## 10. Bảo mật cấu hình và ranh giới tin cậy

Cấu hình có thể ảnh hưởng đến quyền truy cập, endpoint, tính năng và hành vi thực thi. Vì vậy, nó là một phần của bề mặt bảo mật.

### Secret không phải config thông thường

Các giá trị như password, API token, private key và credential không nên được lưu trong file cấu hình công khai hoặc log. Thay vào đó, cấu hình có thể tham chiếu tên secret:

~~~yaml
database:
  host: db.internal
  username: service_user
  passwordRef:
    secretName: order-api-db
    key: password
~~~

Runtime lấy secret qua cơ chế được cấp quyền. Cần kiểm soát quyền đọc, xoay vòng, audit và tránh đưa secret vào exception message hoặc effective config dump.

### Cấu hình không đáng tin cậy

Nếu người dùng, tenant hoặc plugin có thể gửi cấu hình, cần xem nội dung đó là input không đáng tin cậy:

- Kiểm tra schema và giới hạn kích thước/depth.
- Giới hạn số phần tử, độ dài chuỗi và thời gian parse.
- Chỉ cho phép các field được công bố.
- Không dùng dynamic class loading hoặc reflection tùy ý từ tên class do config cung cấp.
- Giới hạn hàm và tài nguyên nếu có biểu thức/DSL.
- Kiểm tra quyền đối với mọi thao tác mà cấu hình có thể kích hoạt.

Validation cú pháp không đủ để bảo đảm an toàn. Một cấu hình hoàn toàn hợp lệ về schema vẫn có thể yêu cầu endpoint nội bộ bị cấm hoặc cấp quyền vượt quá chính sách.

## 11. Kiểm thử cấu hình, đặc tả và chương trình

Ba loại đầu vào cần các lớp kiểm thử khác nhau, dù chúng có thể dùng chung một bộ test tích hợp.

### Kiểm thử dữ liệu cấu hình

- Cấu hình hợp lệ được parse đúng kiểu.
- Field bắt buộc bị thiếu được báo rõ.
- Giá trị ngoài miền bị từ chối.
- Default được áp dụng đúng.
- Precedence giữa file, environment và command line đúng như tài liệu.
- Field lạ hoặc field deprecated được xử lý theo chính sách.
- Secret không xuất hiện trong log.

### Kiểm thử đặc tả hành vi

- Mọi invariant được kiểm tra.
- Các trường hợp biên và dữ liệu unknown được xử lý rõ.
- Hai quy tắc mâu thuẫn tạo kết quả conflict/invalid có giải thích.
- Thay đổi desired state dẫn đến hành động phù hợp.
- Controller hội tụ và không tạo side effect lặp ngoài ý muốn.
- Policy được kiểm tra trên cả trường hợp cho phép và từ chối.

### Kiểm thử chương trình thực thi

- Unit test cho các nhánh và phép tính.
- Integration test cho API, database và hệ thống bên ngoài.
- Kiểm thử lỗi, timeout, retry và cancellation.
- Kiểm tra idempotency khi thao tác có thể được chạy lại.
- Kiểm thử concurrency và thứ tự sự kiện nếu có.
- Kiểm tra quyền và giới hạn tài nguyên.

### Kiểm thử kết hợp

Một cấu hình hợp lệ có thể kích hoạt chương trình sai; một chương trình đúng có thể nhận đặc tả sai. Do đó, nên có integration test với:

1. Một phiên bản config cụ thể.
2. Một phiên bản schema và behavior specification cụ thể.
3. Một phiên bản chương trình cụ thể.
4. Một tập dữ liệu hoặc trạng thái ban đầu xác định.
5. Kết quả và tác dụng phụ mong đợi.

Tập hợp này tạo thành một đơn vị có thể tái hiện. Khi có sự cố, nhóm phát triển có thể xác định lỗi đến từ dữ liệu cấu hình, đặc tả, chương trình hay môi trường thực thi.

## 12. Một quy trình xử lý đầu vào rõ ràng

Một hệ thống có thể tổ chức pipeline như sau:

~~~text
Nguồn config / desired spec
          |
          v
      Load / Parse
          |
          v
      Schema validation
          |
          v
   Merge và precedence
          |
          v
 Semantic / policy validation
          |
          v
  Effective configuration
          |
          v
 Runtime / controller / solver
          |
          v
   Kết quả và side effects
~~~

Không phải hệ thống nào cũng cần đủ mọi bước. Một ứng dụng nhỏ có thể chỉ parse và validate; một nền tảng desired-state có thể cần merge, policy evaluation và reconciliation. Nhưng mỗi bước nên có trách nhiệm rõ ràng và lỗi nên được báo tại đúng tầng.

Đặc biệt, không nên để bước load config âm thầm thực hiện side effect khó dự đoán. Tách việc đọc/kiểm tra dữ liệu khỏi việc áp dụng thay đổi giúp kiểm thử, review và rollback dễ hơn.

## 13. Cách quyết định nên dùng config, behavior spec hay code

Hãy bắt đầu từ bản chất yêu cầu:

| Câu hỏi | Lựa chọn thường phù hợp |
|---|---|
| Chỉ cần thay một tham số theo môi trường? | Dữ liệu cấu hình |
| Cần mô tả invariant, policy hoặc trạng thái cần duy trì? | Đặc tả hành vi/desired state |
| Cần thuật toán, vòng lặp, xử lý lỗi và I/O cụ thể? | Chương trình thực thi |
| Nhiều nguồn cần đóng góp giá trị theo quy tắc? | Đặc tả + engine hợp nhất hoặc arbitration |
| Người dùng cần biểu đạt điều kiện có giới hạn? | DSL hoặc policy language có schema và sandbox |
| Logic cần kiểm soát phiên bản, review và test như phần mềm? | Mã nguồn hoặc DSL được quản lý như mã |

Một số nguyên tắc thực hành:

1. Giữ config data đơn giản, có kiểu và có schema.
2. Đặt policy/invariant ở nơi có thể kiểm tra và giải thích.
3. Để chương trình thực thi chịu trách nhiệm về thuật toán và tác dụng phụ.
4. Không để nhiều nguồn cùng ghi một giá trị nếu chưa có quy tắc ownership/precedence.
5. Quản lý DSL có biểu thức với mức kỷ luật tương tự mã nguồn.
6. Lưu đủ phiên bản và provenance để tái hiện hành vi.

## Kết luận

Dữ liệu cấu hình cung cấp các giá trị để điều chỉnh chương trình; đặc tả hành vi mô tả điều kiện, chính sách hoặc trạng thái hệ thống phải đáp ứng; chương trình thực thi mô tả cách tính toán và tạo tác dụng phụ. Một file YAML hay JSON có thể đóng vai trò ở bất kỳ lớp nào, tùy schema và engine diễn giải nó. Thiết kế tốt làm rõ ranh giới giữa các lớp, kiểm tra cấu hình bằng schema, đánh giá đặc tả bằng policy/constraint engine và quản lý logic thực thi như phần mềm. Khi cần DSL, hãy xác định rõ khả năng biểu đạt và quyền mà runtime cấp cho nó. Nhờ vậy, cấu hình dễ thay đổi, đặc tả dễ kiểm chứng và chương trình dễ kiểm thử, vận hành.
