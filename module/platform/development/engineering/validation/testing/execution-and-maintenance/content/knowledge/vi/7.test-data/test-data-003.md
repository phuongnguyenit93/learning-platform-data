# Kiểm soát tính duy nhất của khóa, email và mã định danh

Dữ liệu kiểm thử thường chứa các giá trị dùng để nhận diện hoặc tra cứu một bản ghi, chẳng hạn khóa tài khoản, email, mã khách hàng, mã đơn hàng, username hoặc mã giao dịch. Những giá trị này có thể phải duy nhất trong một phạm vi nhất định. Nếu test data không kiểm soát tính duy nhất, các test có thể ghi đè dữ liệu của nhau, thất bại không ổn định, tạo bản ghi trùng hoặc kiểm tra sai quy tắc nghiệp vụ.

Kiểm soát tính duy nhất cần được thiết kế từ quy tắc dữ liệu của sản phẩm, sau đó được phản ánh trong database constraint, validation, factory/fixture và test case. Nhóm phải biết **giá trị nào cần duy nhất, duy nhất trong phạm vi nào, cách chuẩn hóa và so sánh ra sao, ai tạo giá trị và cách xử lý khi có xung đột**. Mục tiêu là dữ liệu test có thể tái lập, chạy song song an toàn và chứng minh được hệ thống từ chối hoặc xử lý đúng các trường hợp trùng.

## 1. Phân biệt định danh, khóa và thuộc tính duy nhất

Các trường dữ liệu có vẻ giống nhau nhưng có vai trò khác nhau:

- **Primary key:** khóa chính dùng để nhận diện một bản ghi trong mô hình dữ liệu, thường là số sequence, UUID hoặc một giá trị do hệ thống sinh.
- **Business identifier:** mã có ý nghĩa nghiệp vụ, ví dụ mã khách hàng, mã đơn hàng, số hóa đơn hoặc mã hợp đồng.
- **Natural key:** thuộc tính hoặc tổ hợp thuộc tính vốn có của đối tượng và có thể dùng để nhận diện, như số hộ chiếu hoặc mã đăng ký theo quy tắc nghiệp vụ.
- **Alternate key:** một khóa duy nhất khác ngoài khóa chính, ví dụ username hoặc mã khách hàng.
- **Unique attribute:** thuộc tính phải không trùng trong một phạm vi xác định, ví dụ email đăng nhập trong một tenant.
- **Idempotency key:** khóa dùng để nhận diện một yêu cầu hoặc lần xử lý lặp, giúp tránh thực hiện cùng một tác vụ nhiều lần. Nó không nhất thiết là ID của bản ghi nghiệp vụ.

Không nên mặc định mọi ID đều cần duy nhất toàn hệ thống hoặc email luôn là khóa chính. Một hệ thống có thể dùng UUID làm primary key, email làm alternate key và mã đơn hàng chỉ duy nhất trong một cửa hàng hoặc tenant. Quy tắc cụ thể phải xuất phát từ domain và được ghi rõ.

## 2. Xác định phạm vi duy nhất trước khi tạo test data

Một giá trị có thể duy nhất ở phạm vi toàn hệ thống, theo tenant, theo tổ chức, theo loại đối tượng hoặc theo một tổ hợp trường. Nếu phạm vi không được xác định, nhóm dễ tạo test sai kỳ vọng.

| Phạm vi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Toàn hệ thống (global) | Không có hai bản ghi nào trong toàn hệ thống dùng cùng giá trị | Mã giao dịch toàn cục |
| Theo tenant | Giá trị được phép lặp ở tenant khác nhau nhưng không được lặp trong cùng tenant | Email đăng nhập theo tenant |
| Theo tổ chức hoặc tài khoản cha | Giá trị duy nhất trong một vùng sở hữu cụ thể | Mã nhân viên trong một công ty |
| Theo loại đối tượng | Cùng giá trị có thể tồn tại ở các loại bản ghi khác nhau | Mã `001` ở hai namespace khác nhau |
| Theo tổ hợp trường | Chỉ tổ hợp nhiều trường phải duy nhất | `(country_code, phone_number)` hoặc `(tenant_id, external_ref)` |
| Theo trạng thái | Chỉ bản ghi đang hoạt động phải duy nhất | Username của tài khoản chưa bị xóa |

Ví dụ, nếu email chỉ cần duy nhất trong một tenant, hai tenant có thể cùng đăng ký `user@example.test`. Nếu quy tắc là duy nhất toàn hệ thống, cùng dữ liệu phải bị từ chối. Test cần thể hiện đúng phạm vi này.

Trước khi viết test, hãy trả lời:

1. Trường hoặc tổ hợp trường nào cần duy nhất?
2. Phạm vi là global, tenant, parent, loại đối tượng hay trạng thái?
3. Có phân biệt chữ hoa/chữ thường, khoảng trắng, dấu hoặc Unicode không?
4. Giá trị có được tái sử dụng sau khi bản ghi bị xóa hoặc vô hiệu hóa không?
5. Quy tắc áp dụng cho cả API, import, background job và thao tác quản trị không?
6. Khi trùng, hệ thống trả lỗi, trả bản ghi hiện có hay xử lý theo idempotency?

## 3. Chuẩn hóa giá trị trước khi so sánh

Tính duy nhất không chỉ phụ thuộc vào chuỗi được gửi lên. Hệ thống có thể chuẩn hóa dữ liệu trước khi lưu hoặc so sánh. Test cần xác minh quy tắc chuẩn hóa nhất quán giữa giao diện, API, service và database.

### Email

Với email, cần định nghĩa rõ cách xử lý chữ hoa/chữ thường và khoảng trắng. Tên miền email không phân biệt chữ hoa/chữ thường. Phần local-part trước dấu `@` theo chuẩn email có thể phân biệt chữ hoa/chữ thường, dù nhiều ứng dụng chọn quy tắc đăng nhập không phân biệt hoa/thường cho toàn địa chỉ. Vì vậy, không nên tự giả định mọi hệ thống đều xử lý email giống nhau.

Các trường hợp nên xem xét:

- Loại bỏ khoảng trắng ở đầu/cuối nếu sản phẩm quy định trim trước khi lưu.
- Chuẩn hóa domain về dạng chữ thường.
- Xác định có chuyển toàn bộ email về chữ thường để so sánh hay không.
- Xác định chính sách Unicode và IDN nếu sản phẩm chấp nhận địa chỉ quốc tế hóa.
- Không tự loại bỏ dấu `+tag` hoặc dấu chấm trong local-part dựa trên hành vi của một nhà cung cấp email. Đây không phải quy tắc chung cho mọi nhà cung cấp.

Ví dụ nếu sản phẩm quy định email không phân biệt hoa/thường và trim khoảng trắng, các đầu vào `Alice@Example.test`, `alice@example.test` và ` alice@example.test ` có thể cùng ánh xạ tới một khóa chuẩn hóa. Nếu sản phẩm không có quy tắc như vậy, test không được tự áp đặt kết quả đó.

### Username, mã và khóa dạng chuỗi

Với username hoặc mã định danh, cần quy định:

- Có phân biệt chữ hoa/chữ thường không?
- Có trim khoảng trắng hay từ chối khoảng trắng?
- Có cho phép dấu gạch, dấu chấm, ký tự Unicode hoặc ký tự đặc biệt không?
- Có chuẩn hóa Unicode về NFC/NFKC hoặc một dạng khác không?
- Có giới hạn độ dài và bảng ký tự không?
- Có phân biệt số 0 ở đầu, ví dụ `00123` và `123` không?

Chuẩn hóa cần được áp dụng nhất quán. Nếu API trim nhưng database so sánh theo collation khác, hoặc import bỏ qua bước chuẩn hóa, hai luồng có thể tạo kết quả không giống nhau.

### Mã số và định danh bên ngoài

Không chuyển một mã sang số nếu các số 0 ở đầu có ý nghĩa. Ví dụ `00042` có thể là mã khác `42`. Với mã do đối tác cung cấp, lưu đúng định dạng theo contract và xác định phạm vi duy nhất như `(provider_id, external_id)`.

## 4. Thể hiện quy tắc bằng database constraint

Validation ở tầng ứng dụng giúp trả thông báo thân thiện, nhưng không đủ để bảo đảm tính duy nhất khi nhiều request đến đồng thời. Hai request có thể cùng kiểm tra “chưa tồn tại”, rồi cùng chèn bản ghi. Database unique constraint hoặc unique index là lớp bảo vệ cuối cùng.

Ví dụ một số quy tắc thường gặp:

```sql
-- Email duy nhất trên toàn hệ thống
CREATE UNIQUE INDEX uq_users_email_key
ON users (email_key);

-- Mã ngoài duy nhất trong phạm vi tenant
CREATE UNIQUE INDEX uq_external_ref_tenant
ON external_records (tenant_id, external_ref);

-- Username duy nhất trong số tài khoản đang hoạt động
CREATE UNIQUE INDEX uq_active_username
ON users (username_key)
WHERE deleted_at IS NULL;
```

Đây là ví dụ SQL minh họa; cú pháp partial index và cách biểu diễn khóa chuẩn hóa phụ thuộc database. `email_key` hoặc `username_key` là giá trị chuẩn hóa được hệ thống định nghĩa và duy trì nhất quán. Cần kiểm tra constraint thực tế của schema thay vì chỉ dựa vào tên field trong model.

### Unique constraint và unique index

Một số hệ quản trị biểu diễn constraint duy nhất bằng index; một số tính năng như partial unique index có thể được khai báo trực tiếp dưới dạng index. Dù cách triển khai khác nhau, mục tiêu là database từ chối hai bản ghi vi phạm cùng quy tắc duy nhất.

Với khóa ghép, thứ tự và thành phần của các cột phải phản ánh đúng phạm vi nghiệp vụ. Nếu `(tenant_id, email_key)` là duy nhất, chỉ kiểm tra `email_key` riêng lẻ sẽ tạo quy tắc chặt hơn dự kiến; ngược lại, chỉ kiểm tra tenant mà không có email sẽ không bảo đảm yêu cầu.

### NULL và giá trị rỗng

Hành vi unique với `NULL` khác nhau giữa các hệ quản trị và có thể được điều chỉnh bằng tính năng riêng. Cần xác định field có bắt buộc hay không, `NULL` có được lặp không và chuỗi rỗng có được xem như một giá trị hợp lệ không. Nếu email bắt buộc, nên kết hợp `NOT NULL` với unique constraint phù hợp; không dựa vào unique constraint để tự xử lý mọi trường hợp thiếu giá trị.

## 5. Tạo test data duy nhất và có thể tái lập

Test data cần tránh xung đột giữa các lần chạy, giữa test case và giữa worker chạy song song. Giá trị cố định như `user@example.test` có thể phù hợp trong database riêng được reset cho mỗi test, nhưng sẽ gây lỗi nếu nhiều test cùng ghi vào một database dùng chung.

### Factory thay vì hard-code dữ liệu dùng chung

Nên tạo dữ liệu qua factory hoặc builder có thể nhận seed và phạm vi chạy. Ví dụ:

```text
create_test_user(
  run_id = "run-8421",
  worker_id = "worker-03",
  test_id = "AUTH-EMAIL-001"
)
```

Factory có thể sinh email dạng `auth-email-001-run-8421-worker-03@example.test` và trả lại cả giá trị đã tạo để test sử dụng. Tên miền `.test` được dành riêng cho mục đích kiểm thử; không dùng địa chỉ thật của người dùng.

Với mã định danh, có thể kết hợp prefix theo test suite, run ID, worker ID và một sequence trong phạm vi run. Nếu cần dữ liệu xác định hoàn toàn để tái lập, dùng seed ổn định và quy tắc sinh có kiểm soát. Tuy nhiên, khi nhiều worker cùng chạy, seed giống nhau vẫn có thể tạo trùng; cần thêm namespace hoặc sequence riêng cho từng worker.

### Các chiến lược sinh giá trị

| Chiến lược | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| Giá trị cố định | Test chạy trong database riêng, được reset trước mỗi lần | Dễ đọc, nhưng không an toàn nếu chia sẻ dữ liệu |
| Sequence tăng dần | Một worker hoặc một database có bộ cấp số tập trung | Cần quản lý reset và tính duy nhất khi chạy song song |
| UUID/random identifier | Cần giảm khả năng va chạm giữa nhiều lần chạy | Vẫn phải có unique constraint và lưu giá trị đã sinh để truy vết |
| Seeded deterministic generator | Cần tái lập chính xác dữ liệu theo seed | Cần namespace theo run/worker để tránh trùng giữa các tiến trình |
| Run-scoped namespace | Nhiều test hoặc worker dùng chung hệ thống | Phải cleanup theo namespace và tránh tái sử dụng namespace còn hoạt động |

Không nên dựa vào timestamp đơn lẻ nếu độ phân giải thời gian không đủ hoặc nhiều worker có thể tạo giá trị trong cùng một khoảng. Cũng không nên dùng random generator để thay thế database constraint. Generator tạo dữ liệu phù hợp; database vẫn phải bảo vệ invariant.

## 6. Cô lập dữ liệu khi chạy song song

Chạy song song làm tăng nguy cơ va chạm nếu test dùng chung email, username, mã đơn hoặc tài khoản. Mỗi test hoặc worker cần có phạm vi dữ liệu độc lập.

Các cách cô lập thường dùng:

- Database/schema riêng cho mỗi job hoặc worker.
- Tenant hoặc namespace riêng cho từng run.
- Prefix có run ID, worker ID và test ID trong các giá trị cần duy nhất.
- Transaction rollback nếu toàn bộ thao tác và hệ thống phụ thuộc hỗ trợ.
- Fixture được tạo mới cho mỗi test và cleanup sau khi hoàn tất.
- Tài khoản riêng cho từng worker nếu test thay đổi trạng thái tài khoản.

Ví dụ, hai worker cùng tạo tài khoản `qa@example.test` trong một database tích hợp sẽ tranh chấp. Nếu mỗi worker có tenant riêng và quy tắc email duy nhất theo tenant, có thể dùng cùng email mà không vi phạm. Nếu email duy nhất toàn hệ thống, cần tạo giá trị riêng cho mỗi worker.

Không dùng chung một fixture có trạng thái thay đổi giữa nhiều test nếu không có cơ chế khóa hoặc cô lập. Nếu test A xóa user trong khi test B đang kiểm tra đăng nhập, kết quả của B có thể phụ thuộc thứ tự chạy.

## 7. Thiết kế test xác minh tính duy nhất

Một bộ test đầy đủ cần kiểm tra cả trường hợp hợp lệ, trùng chính xác, trùng sau chuẩn hóa và phạm vi cho phép lặp.

### Kiểm tra giá trị mới và giá trị trùng

Với một trường email duy nhất toàn hệ thống, các trường hợp cơ bản gồm:

| Trường hợp | Dữ liệu | Kết quả mong đợi |
| --- | --- | --- |
| Email mới | `alice@example.test` chưa tồn tại | Tạo tài khoản thành công |
| Trùng chính xác | `alice@example.test` đã tồn tại | Từ chối theo quy tắc nghiệp vụ |
| Khác chữ hoa/thường | `Alice@Example.test` khi email không phân biệt hoa/thường | Từ chối nếu chuẩn hóa đưa về cùng khóa |
| Có khoảng trắng | ` alice@example.test ` | Trim rồi từ chối, hoặc từ chối định dạng theo policy |
| Khác tenant | Cùng email ở tenant khác | Cho phép hoặc từ chối theo phạm vi đã định nghĩa |
| Tái sử dụng sau xóa mềm | Email thuộc tài khoản `deleted_at` khác `NULL` | Theo quy tắc unique index và chính sách sản phẩm |

Không nên kiểm tra case sensitivity hoặc trim nếu sản phẩm chưa định nghĩa chính sách. Trước hết phải chốt expected behavior trong requirement, sau đó viết test tương ứng.

### Kiểm tra khóa ghép

Nếu mã ngoài chỉ duy nhất trong tenant, cần kiểm tra:

- Cùng tenant, cùng external ID: bị từ chối.
- Khác tenant, cùng external ID: được phép nếu quy tắc cho phép.
- Cùng tenant, khác external ID: được phép.
- Thiếu tenant hoặc external ID: xử lý theo validation bắt buộc.

### Kiểm tra nhiều đường ghi dữ liệu

Quy tắc duy nhất cần được bảo vệ qua mọi luồng tạo hoặc cập nhật dữ liệu, không chỉ endpoint đăng ký. Hãy xem xét API, giao diện, import CSV, admin tool, background job, consumer sự kiện và thao tác migration. Nếu một luồng bỏ qua validation ứng dụng, database constraint vẫn phải bảo vệ invariant.

## 8. Kiểm tra tính duy nhất trong điều kiện cạnh tranh

Hai request đồng thời có thể cùng vượt qua bước kiểm tra tồn tại trước khi một request kịp ghi dữ liệu. Đây là race condition phổ biến nếu ứng dụng chỉ làm theo trình tự “query xem có chưa, rồi insert”.

Ví dụ tình huống:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: SELECT email_key (chưa tồn tại)
    B->>DB: SELECT email_key (chưa tồn tại)
    A->>DB: INSERT user
    DB-->>A: INSERT thành công
    B->>DB: INSERT user cùng email_key
    DB-->>B: Unique constraint violation
```

Test concurrency nên tạo hai hoặc nhiều request đồng thời với cùng khóa chuẩn hóa, dùng barrier hoặc cơ chế đồng bộ để tăng khả năng chúng cùng đi tới bước ghi. Kết quả mong đợi là chỉ một bản ghi được tạo; các request còn lại nhận lỗi xung đột có thể xử lý được. Không nên chỉ kiểm tra response của request mà cần xác minh trạng thái cuối trong database.

Một test có thể kiểm tra:

1. Tạo context mới và bảo đảm khóa chưa tồn tại.
2. Chuẩn bị hai request hợp lệ cùng dùng khóa đó.
3. Đồng bộ để gửi hai request gần như đồng thời.
4. Thu thập response, lỗi và thời gian xử lý.
5. Truy vấn database để xác minh chỉ có một bản ghi phù hợp.
6. Kiểm tra request thất bại không để lại dữ liệu dở dang.

Kết quả chi tiết phụ thuộc API: hệ thống có thể trả HTTP `409 Conflict`, mã lỗi domain riêng hoặc response khác theo contract. Test nên xác minh contract đã thống nhất, không phụ thuộc vào thông báo lỗi nội bộ của database.

## 9. Xử lý lỗi unique constraint ở tầng ứng dụng

Database thường trả lỗi vi phạm unique constraint. Ứng dụng cần nhận diện lỗi đó và ánh xạ thành kết quả nghiệp vụ có thể hiểu được, thay vì trả stack trace hoặc thông tin schema nội bộ cho người dùng.

Các điểm cần kiểm tra:

- Đúng constraint hoặc khóa nào bị vi phạm.
- API trả status và error code theo contract.
- Nội dung lỗi không tiết lộ SQL, tên bảng nội bộ hoặc dữ liệu của bản ghi khác.
- Transaction được rollback hoặc xử lý đúng để không lưu dữ liệu một phần.
- Các side effect như gửi email, phát event hoặc tạo audit record không bị thực hiện sai khi insert thất bại.
- Retry chỉ được dùng khi phù hợp; xung đột do cùng khóa thường cần trả lỗi hoặc xử lý idempotency, không retry vô hạn.

Nếu ứng dụng có bước pre-check để hiển thị thông báo sớm, vẫn phải xử lý trường hợp database từ chối tại thời điểm ghi. Pre-check cải thiện trải nghiệm; unique constraint bảo đảm tính đúng đắn trong điều kiện cạnh tranh.

## 10. Phân biệt unique key với idempotency key

Hai loại khóa thường bị nhầm lẫn:

| Khóa | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unique business key | Ngăn hai đối tượng nghiệp vụ có cùng định danh theo phạm vi | Email tài khoản, mã hóa đơn |
| Primary key | Nhận diện một bản ghi cụ thể | UUID của user hoặc order |
| Idempotency key | Nhận diện các lần gửi lại cùng một yêu cầu | Khóa của request tạo payment |

Một request retry với cùng idempotency key có thể trả lại kết quả của request ban đầu thay vì tạo thêm giao dịch. Đây là hành vi khác với việc từ chối một tài khoản mới có email đã được sử dụng.

Test idempotency cần xác minh cùng key và cùng payload được xử lý theo chính sách; cùng key nhưng payload khác phải được xử lý theo contract; key khác nhau có thể đại diện cho yêu cầu mới. Phạm vi duy nhất của idempotency key cũng cần được định nghĩa, ví dụ theo tenant, endpoint hoặc loại operation.

## 11. Quản lý xung đột khi import và đồng bộ dữ liệu

Import dữ liệu thường đưa nhiều bản ghi vào hệ thống cùng lúc, vì vậy có thể gặp khóa trùng trong file, trùng với dữ liệu hiện có hoặc trùng sau khi chuẩn hóa.

Trước khi import, có thể thực hiện kiểm tra:

- Trùng trong chính file đầu vào.
- Trùng với dữ liệu hiện có trong phạm vi duy nhất.
- Trùng sau khi trim, chuẩn hóa case hoặc Unicode.
- Trùng khóa ghép theo tenant hoặc parent.
- Thiếu giá trị bắt buộc hoặc giá trị không hợp lệ.

Kết quả import cần chỉ ra bản ghi nào được chấp nhận, bản ghi nào bị từ chối và lý do. Nếu import hỗ trợ chế độ upsert, cần xác định rõ trường nào dùng để tìm bản ghi hiện có và trường nào được phép cập nhật. Không nên biến mọi lỗi trùng thành upsert vì có thể ghi đè nhầm dữ liệu.

Test nên bao gồm file có một dòng trùng, nhiều dòng cùng trùng, bản ghi trùng sau chuẩn hóa và lỗi xảy ra giữa batch. Cần xác minh chính sách transaction: toàn bộ batch rollback hay chỉ các dòng lỗi bị loại bỏ. Report cần giữ row number hoặc external reference để truy vết.

## 12. Cleanup và vòng đời test data

Cleanup là một phần của kiểm soát tính duy nhất. Nếu test để lại user, email hoặc mã giao dịch trong database dùng chung, lần chạy sau có thể thất bại dù code không thay đổi.

Các nguyên tắc:

- Gắn dữ liệu test với run ID, worker ID hoặc namespace để tìm và dọn đúng bản ghi.
- Dùng `try/finally`, teardown hoặc fixture lifecycle để thực hiện cleanup khi test pass hoặc fail.
- Xác minh cleanup đã hoàn tất; nếu cleanup thất bại, ghi log và trạng thái riêng.
- Không xóa dữ liệu chỉ dựa trên email hoặc prefix có thể trùng với dữ liệu khác.
- Với dữ liệu liên kết nhiều bảng, dọn theo thứ tự phụ thuộc hoặc dùng cascade đã được kiểm soát.
- Với test cần giữ bằng chứng, lưu ID và artifact trước khi dọn dữ liệu.
- Không reset database dùng chung khi còn test hoặc worker khác đang sử dụng.

Nếu sản phẩm dùng soft delete, test cần xác minh chính sách tái sử dụng khóa sau khi xóa mềm. Một unique index có điều kiện có thể chỉ áp dụng cho bản ghi đang hoạt động. Nếu test chỉ xóa cứng trong teardown, nó sẽ không phát hiện lỗi liên quan tới soft delete.

## 13. Các sai lệch thường gặp

| Sai lệch | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng email cố định trong database dùng chung | Test đụng dữ liệu từ lần chạy khác | Sinh email theo run/worker/test namespace |
| Chỉ kiểm tra trùng ở tầng ứng dụng | Race condition vẫn tạo được bản ghi trùng | Dùng unique constraint và test cạnh tranh |
| Không xác định phạm vi duy nhất | Từ chối dữ liệu hợp lệ hoặc cho phép dữ liệu sai | Ghi rõ global, tenant, parent hoặc composite scope |
| Chuẩn hóa không nhất quán | Cùng một định danh được lưu thành nhiều dạng | Chốt canonicalization và kiểm tra mọi đường ghi |
| Xóa mềm nhưng unique index không phù hợp | Không thể tái sử dụng hoặc vô tình tạo trùng | Kiểm tra partial/filtered unique rule theo policy |
| Dùng random mà không lưu seed/giá trị | Khó tái lập và điều tra | Ghi seed, ID sinh ra và run context |
| Cleanup xóa theo prefix quá rộng | Xóa nhầm dữ liệu của worker khác | Cleanup theo namespace và owner của run |
| Xử lý mọi lỗi database như lỗi chung | API khó dùng và khó phân tích | Ánh xạ unique violation sang error code domain |

## 14. Checklist thiết kế và vận hành test data duy nhất

Trước khi tạo hoặc chạy test có khóa, email hay mã định danh, hãy xác nhận:

- [ ] Đã xác định trường cần duy nhất và phạm vi duy nhất.
- [ ] Đã định nghĩa trim, case sensitivity, Unicode và quy tắc chuẩn hóa.
- [ ] Unique constraint/index trong database khớp với quy tắc nghiệp vụ.
- [ ] `NULL`, chuỗi rỗng, soft delete và tái sử dụng khóa có hành vi rõ ràng.
- [ ] Factory/fixture tạo giá trị riêng cho test, run và worker khi cần.
- [ ] Dữ liệu có thể tái lập và lưu được seed hoặc ID đã sinh.
- [ ] Test bao phủ giá trị mới, trùng chính xác, trùng sau chuẩn hóa và khóa ghép.
- [ ] Có test concurrency để xác minh chỉ một bản ghi được tạo khi request tranh chấp.
- [ ] API xử lý unique violation theo contract và không để lại side effect sai.
- [ ] Import, background job và các đường ghi khác tuân thủ cùng quy tắc.
- [ ] Cleanup có namespace, an toàn khi chạy song song và có xác minh.
- [ ] Report lưu test ID, run ID, giá trị định danh đã sinh và bằng chứng cần thiết.

Kiểm soát tính duy nhất không chỉ là tạo ra các chuỗi khác nhau trong fixture. Đó là việc chuyển quy tắc định danh của sản phẩm thành constraint có hiệu lực, cách chuẩn hóa nhất quán, dữ liệu test được cô lập và các trường hợp cạnh tranh được kiểm tra. Khi phạm vi duy nhất và vòng đời dữ liệu được xác định rõ, test suite sẽ ít xung đột hơn, dễ chạy song song và có thể chứng minh hệ thống bảo vệ dữ liệu đúng trong cả điều kiện bình thường lẫn đồng thời.
