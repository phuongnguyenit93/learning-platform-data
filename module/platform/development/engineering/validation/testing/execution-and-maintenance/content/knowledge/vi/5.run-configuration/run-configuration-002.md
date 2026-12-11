# Thứ tự ưu tiên giữa tệp cấu hình, biến môi trường và dòng lệnh

Một lần chạy kiểm thử có thể nhận thiết lập từ nhiều nơi: giá trị mặc định trong chương trình, tệp cấu hình, biến môi trường và tham số dòng lệnh. Mỗi nguồn phục vụ một nhu cầu khác nhau. Giá trị mặc định giúp công cụ chạy được với thiết lập cơ bản; tệp cấu hình lưu quy ước của dự án; biến môi trường đưa thông tin của máy hoặc pipeline vào tiến trình; tham số dòng lệnh cho phép điều chỉnh một lần chạy cụ thể.

Khi cùng một khóa xuất hiện ở nhiều nguồn, hệ thống cần biết giá trị nào có hiệu lực. Một quy ước phổ biến là **giá trị mặc định → tệp cấu hình → biến môi trường → tham số dòng lệnh**, trong đó nguồn bên phải có quyền ghi đè nguồn bên trái. Theo quy ước này, CLI có ưu tiên cao nhất. Tuy nhiên, đây không phải quy luật chung cho mọi framework. Một số công cụ có thứ tự khác, có profile riêng hoặc chỉ cho phép một số khóa được ghi đè từ một số nguồn nhất định. Nhóm phải xác minh và tài liệu hóa hành vi thực tế của công cụ mình sử dụng.

Trong vận hành kiểm thử, quy tắc ưu tiên cấu hình ảnh hưởng trực tiếp đến môi trường, dữ liệu, phạm vi test và kết quả thực thi. Nếu người chạy tưởng đang kiểm thử trên staging nhưng một biến môi trường cũ trỏ đến production, kết quả có thể sai lệch và gây tác động ngoài dự kiến. Nếu một giá trị CLI không ghi đè như mong đợi, nhóm có thể mất thời gian điều tra nhầm lỗi sản phẩm. Hiểu rõ nguồn cấu hình, cách hợp nhất và giá trị hiệu lực giúp lần chạy có thể tái lập và truy vết.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích vai trò của giá trị mặc định, tệp cấu hình, biến môi trường và tham số dòng lệnh.
- Mô tả thứ tự ưu tiên và phân biệt thứ tự đọc với thứ tự ghi đè.
- Xác định giá trị hiệu lực khi nhiều nguồn cùng khai báo một khóa.
- Phân biệt khóa không được cung cấp với giá trị rỗng, null, false và 0.
- Giải thích cách hợp nhất khóa lồng nhau, danh sách và nhiều tệp cấu hình.
- Xác thực cấu hình trước khi chạy test và xử lý trường hợp cấu hình không hợp lệ.
- Ghi nhận nguồn của giá trị hiệu lực, bảo vệ secret và tái lập cấu hình giữa máy cá nhân với CI/CD.

## 1. Vì sao cấu hình có nhiều nguồn?

Cấu hình lần chạy (run configuration) là tập hợp các giá trị điều khiển cách ứng dụng hoặc test runner hoạt động trong một lần thực thi. Một số khóa thường gặp gồm:

- Môi trường đích như local, test, staging hoặc môi trường chuyên dụng.
- URL của ứng dụng, API, cơ sở dữ liệu và dịch vụ giả lập.
- Timeout, số lần retry, số worker và mức độ chạy song song.
- Test suite, tag, nhóm test hoặc phạm vi chức năng cần chạy.
- Trình duyệt, thiết bị, locale, múi giờ và cờ tính năng.
- Đường dẫn lưu log, báo cáo, trace, ảnh chụp và artifact.
- Cách tạo dữ liệu, làm sạch dữ liệu và khôi phục trạng thái sau khi chạy.

Các nguồn cấu hình giải quyết những phạm vi khác nhau:

| Nguồn | Vai trò | Ví dụ |
|---|---|---|
| Giá trị mặc định | Cung cấp hành vi nền khi không có thiết lập khác | Timeout mặc định, browser mặc định |
| Tệp cấu hình | Lưu thiết lập có cấu trúc và có thể review | Tag cần chạy, cấu hình profile staging |
| Biến môi trường | Đưa thông tin của tiến trình, máy, container hoặc CI vào ứng dụng | Base URL, số worker của runner |
| Tham số dòng lệnh | Điều chỉnh có chủ đích cho một lần chạy | Chạy riêng smoke, bật debug, tăng timeout |

Ví dụ, timeout mặc định là 15 giây. Tệp cấu hình của dự án đặt 20 giây. Pipeline cung cấp biến môi trường đặt 30 giây. Người điều tra lỗi truyền tham số CLI đặt 45 giây. Nếu dự án dùng quy ước mặc định, tệp, môi trường, CLI thì lần chạy đó dùng 45 giây.

Việc có một giá trị trong tệp không có nghĩa giá trị đó chắc chắn được dùng. Nó có thể bị ghi đè bởi nguồn khác hoặc bị loại bỏ khi validation. Vì vậy, cần phân biệt ba khái niệm:

- **Giá trị được khai báo:** một nguồn đã cung cấp giá trị cho khóa.
- **Giá trị hiệu lực:** giá trị thực sự được truyền vào ứng dụng hoặc test runner sau khi hợp nhất và kiểm tra.
- **Nguồn thắng:** nguồn có ưu tiên cao nhất đã cung cấp giá trị hợp lệ cho khóa đó.

Báo cáo lần chạy nên ghi giá trị hiệu lực và nguồn thắng của các khóa quan trọng. Điều này giúp người khác hiểu tại sao hai lần chạy cùng revision có thể dùng timeout, endpoint hoặc tập test khác nhau.

## 2. Thứ tự ưu tiên thường dùng

Một mô hình phổ biến là:

~~~text
Ưu tiên cao
    Tham số dòng lệnh (CLI)
              |
              v
    Biến môi trường (Environment)
              |
              v
    Tệp cấu hình (Configuration file)
              |
              v
    Giá trị mặc định (Built-in defaults)
Ưu tiên thấp
~~~

Nguồn ở phía trên ghi đè nguồn phía dưới khi cùng khai báo một khóa và giá trị được xem là đã cung cấp.

| Thứ tự | Nguồn | Phạm vi thường dùng | Ví dụ |
|---:|---|---|---|
| 1 – cao nhất | CLI | Một lần chạy hoặc thao tác cụ thể | Chạy một tag, bật trace |
| 2 | Biến môi trường | Tiến trình, job, container hoặc môi trường triển khai | URL staging, giới hạn worker |
| 3 | Tệp cấu hình | Dự án, suite hoặc profile | Browser, timeout cơ sở, test tags |
| 4 – thấp nhất | Giá trị mặc định | Hành vi nền của chương trình | Timeout mặc định, số lần retry mặc định |

Giả sử khóa target được khai báo như sau:

~~~yaml
# Tệp cấu hình
target: dev
~~~

~~~text
# Biến môi trường
TEST_TARGET=staging
~~~

~~~text
# Tham số dòng lệnh
--target=preprod
~~~

Với quy ước trên, giá trị hiệu lực là preprod. Tệp vẫn chứa dev, biến môi trường vẫn chứa staging, nhưng cả hai không phải nguồn thắng trong lần chạy này.

### 2.1. Đây là quy ước, không phải thứ tự phổ quát

Không nên suy luận thứ tự ưu tiên chỉ từ tên framework hoặc thói quen của kỹ sư. Một công cụ có thể:

- Đọc CLI trước để biết cần nạp tệp cấu hình nào, nhưng vẫn dùng file và environment để phân giải các khóa khác.
- Cho biến môi trường ưu tiên cao hơn CLI đối với một số thiết lập.
- Không tự động ánh xạ biến môi trường vào cấu hình nếu ứng dụng không triển khai phần ánh xạ.
- Có nguồn bổ sung như remote configuration, secret manager, profile hoặc tham số của pipeline.
- Quy định precedence riêng cho từng nhóm khóa.

Nhóm cần đọc tài liệu của công cụ, kiểm tra mã khởi tạo cấu hình nếu có thể và viết một kiểm thử nhỏ để xác minh hành vi. Kết quả xác minh phải được đưa vào tài liệu vận hành để người khác không phải đoán.

### 2.2. Thứ tự đọc khác với thứ tự ưu tiên

Ứng dụng có thể đọc hoặc phân tích các nguồn theo một thứ tự khác với thứ tự ghi đè. Ví dụ, chương trình phân tích CLI trước để tìm tên profile, sau đó mới nạp file profile. Dù CLI được đọc đầu tiên, giá trị cuối cùng của timeout vẫn có thể tuân theo quy tắc file < environment < CLI.

Vì vậy, khi mô tả quy trình, cần tách bạch:

- **Thứ tự nạp:** thời điểm ứng dụng đọc từng nguồn.
- **Thứ tự ưu tiên:** nguồn nào thắng khi nhiều nguồn cùng cung cấp một khóa.
- **Quy tắc hợp nhất:** các khóa không xung đột hoặc cấu trúc phức tạp được kết hợp như thế nào.

Ba khái niệm này có liên quan nhưng không đồng nghĩa.

## 3. Vai trò và cách quản lý từng nguồn

### 3.1. Giá trị mặc định trong chương trình

Giá trị mặc định giúp ứng dụng chạy được với thiết lập tối thiểu và tạo hành vi nhất quán khi người dùng không khai báo mọi tùy chọn. Chúng thường nằm trong mã nguồn, schema cấu hình hoặc thư viện.

Giá trị mặc định nên:

- Phù hợp với trường hợp sử dụng phổ biến và an toàn.
- Không phụ thuộc vào máy của một cá nhân.
- Không chứa secret hoặc endpoint production ngoài ý muốn.
- Có kiểu dữ liệu, đơn vị và miền giá trị rõ ràng.
- Được thay đổi thông qua review mã nguồn và kiểm thử phù hợp.

Ví dụ:

~~~yaml
target: local
timeout_seconds: 15
retry_count: 0
workers: 1
browser: chromium
headless: true
capture_trace: on-failure
~~~

Đây chỉ là ví dụ. Giá trị thực tế cần phù hợp với test runner và chính sách của dự án. Mặc định nên hướng đến an toàn. Chẳng hạn, không nên mặc định trỏ đến production hoặc tự động bật thao tác có thể xóa dữ liệu thật. Nếu thiếu một cấu hình bắt buộc, ứng dụng nên báo lỗi thay vì âm thầm dùng một endpoint không phù hợp.

### 3.2. Tệp cấu hình

Tệp cấu hình phù hợp với các giá trị có cấu trúc, cần review và dùng chung giữa các thành viên. Các định dạng thường gặp gồm YAML, JSON, TOML và INI.

Ví dụ:

~~~yaml
run:
  target: staging
  timeout_seconds: 20
  retry_count: 1
  workers: 4
  browser: chromium
  tags:
    - smoke
    - checkout
artifacts:
  report: true
  trace: on-failure
  screenshot: on-failure
~~~

Có thể chia tệp theo phạm vi:

- Tệp cơ sở chứa thiết lập chung.
- Tệp profile theo môi trường như test hoặc staging.
- Tệp cục bộ cho máy cá nhân, nếu cần và không chứa bí mật.
- Tệp riêng cho một loại suite hoặc đợt kiểm thử.

Nếu nạp nhiều tệp, phải ghi rõ tệp nào được đọc trước, tệp nào ghi đè tệp nào và đường dẫn tương đối được tính từ đâu. Tệp profile bắt buộc mà không tồn tại nên gây lỗi rõ ràng thay vì âm thầm chạy bằng cấu hình cơ sở.

Tệp cấu hình cần được kiểm tra cú pháp và schema. Một số thư viện bỏ qua khóa không được nhận diện, khiến lỗi chính tả như time_out thay vì timeout không được phát hiện. Nếu công cụ hỗ trợ chế độ từ chối khóa lạ, nên cân nhắc bật để phát hiện lỗi sớm.

### 3.3. Biến môi trường

Biến môi trường là cặp tên và giá trị mà tiến trình nhận từ hệ điều hành, container, runner hoặc pipeline. Chúng phù hợp với thiết lập phụ thuộc môi trường mà không cần sửa tệp cấu hình.

Ví dụ:

~~~bash
TEST_TARGET=staging
TEST_BASE_URL=https://staging.example.test
TEST_TIMEOUT_SECONDS=30
TEST_WORKERS=4
TEST_HEADLESS=true
~~~

Nên dùng tiền tố riêng như TEST_ để tránh xung đột với biến hệ thống hoặc ứng dụng khác. Quy ước ánh xạ tên biến sang khóa phải được thống nhất. Ví dụ, TEST_TIMEOUT_SECONDS có thể ánh xạ đến run.timeout_seconds nếu ứng dụng định nghĩa như vậy.

Biến môi trường thường có kiểu chuỗi. Ứng dụng cần parse và xác thực trước khi dùng:

| Kiểu đích | Ví dụ chuỗi | Cách xử lý |
|---|---|---|
| Integer | 4 | Chuyển thành số nguyên và kiểm tra miền giá trị |
| Boolean | true | Chỉ chấp nhận các biểu diễn được quy định |
| Danh sách | smoke,checkout | Tách theo delimiter đã công bố |
| Enum | staging | Kiểm tra thuộc tập giá trị được phép |
| URL | https://... | Kiểm tra cú pháp và scheme cho phép |

Không nên coi mọi chuỗi khác rỗng là true. Chuỗi false cũng không rỗng. Cần dùng parser có quy tắc rõ và báo lỗi khi giá trị không hợp lệ.

Biến không tồn tại khác với biến tồn tại nhưng có giá trị rỗng. Nếu TEST_TARGET không được đặt, ứng dụng có thể kế thừa target từ tệp. Nếu biến tồn tại với chuỗi rỗng, ứng dụng có thể coi đó là một giá trị ghi đè rồi từ chối ở bước validation. Cách xử lý phải được quy định theo từng khóa.

### 3.4. Tham số dòng lệnh

Tham số dòng lệnh cho phép điều chỉnh một lần thực thi mà không phải sửa file dùng chung hoặc môi trường của tiến trình.

Ví dụ:

~~~bash
test-runner run --target staging --timeout-seconds 45 --retry-count 0 --tag checkout
~~~

CLI thường phù hợp với:

- Chọn suite, test cụ thể hoặc tag.
- Điều chỉnh timeout, số worker hoặc chế độ debug.
- Chọn tệp cấu hình hoặc profile.
- Chỉ định thư mục lưu báo cáo và artifact.
- Bật chế độ dry-run hoặc kiểm tra cấu hình trước khi chạy.

CLI nên có trợ giúp, kiểu dữ liệu, miền giá trị và mô tả rõ ràng. Cần xác định hành vi khi một tham số xuất hiện nhiều lần: lấy giá trị đầu, giá trị cuối, cộng dồn hay báo lỗi. Với cờ boolean, nên phân biệt không truyền cờ với chủ động bật hoặc tắt, ví dụ --headless và --no-headless nếu parser hỗ trợ.

Không nên truyền mật khẩu, token hoặc khóa riêng trực tiếp trên dòng lệnh. Trên một số hệ điều hành, tham số có thể xuất hiện trong danh sách tiến trình, lịch sử terminal hoặc log pipeline. Hãy dùng secret manager hoặc cơ chế cấp secret của nền tảng CI/CD.

## 4. Hợp nhất cấu hình và giải quyết xung đột

Precedence cho biết nguồn nào thắng khi cùng khai báo một khóa. Nó chưa xác định cách kết hợp các khóa khác nhau hoặc cấu trúc lồng nhau. Ứng dụng cần một quy tắc merge rõ ràng.

### 4.1. Hợp nhất theo từng khóa

Với khóa scalar như timeout, browser hoặc target, cách đơn giản là chọn giá trị từ nguồn ưu tiên cao nhất có khai báo hợp lệ.

Giả sử các nguồn cung cấp:

| Khóa | Mặc định | Tệp | Môi trường | CLI | Giá trị hiệu lực |
|---|---|---|---|---|---|
| target | local | dev | staging | preprod | preprod |
| timeout_seconds | 15 | 20 | 30 | Không đặt | 30 |
| workers | 1 | 2 | Không đặt | 6 | 6 |
| browser | chromium | firefox | Không đặt | Không đặt | firefox |

Mỗi khóa được giải quyết độc lập. CLI chỉ truyền workers không có nghĩa toàn bộ cấu hình trong tệp bị loại bỏ.

### 4.2. Đối tượng lồng nhau

Với cấu hình lồng nhau, cần xác định hệ thống dùng deep merge hay thay thế toàn bộ đối tượng.

Tệp cấu hình:

~~~yaml
artifacts:
  report: true
  trace: on-failure
  screenshot: on-failure
~~~

Giả sử biến môi trường hoặc CLI chỉ ghi đè artifacts.trace thành always.

- Với deep merge, report và screenshot vẫn giữ giá trị cũ.
- Với thay thế toàn bộ object, các khóa không được khai báo lại có thể biến mất hoặc quay về default.

Không nên để hành vi này phụ thuộc ngầm vào thư viện. Tài liệu cần nêu rõ cách hợp nhất các khóa lồng nhau và có kiểm thử cho quy tắc đó.

### 4.3. Danh sách và mảng

Danh sách có thể được xử lý theo nhiều cách:

- **Replace:** nguồn ưu tiên cao thay thế toàn bộ danh sách.
- **Append:** nối phần tử từ nguồn sau vào danh sách trước.
- **Unique append:** nối nhưng loại bỏ phần tử trùng.
- **Merge theo định danh:** kết hợp phần tử có cùng khóa, thêm phần tử mới và ghi đè phần tử trùng.

Ví dụ, file khai báo tag [smoke, api], còn CLI truyền [checkout]. Nếu replace, kết quả chỉ là [checkout]; nếu append, kết quả là [smoke, api, checkout].

Với test selection, append có thể khiến phạm vi chạy rộng hơn dự kiến. Replace thường dễ dự đoán hơn cho một lần ghi đè CLI. Dù chọn cách nào, nhóm phải công bố quy tắc và kiểm thử nó.

### 4.4. Giá trị không tồn tại, rỗng, null, false và 0

Các trạng thái sau không giống nhau:

| Trạng thái | Ý nghĩa cần xác định |
|---|---|
| Không khai báo | Nguồn này không cung cấp khóa; thường kế thừa từ nguồn thấp hơn |
| Chuỗi rỗng | Khóa được cung cấp với giá trị rỗng; có thể ghi đè giá trị cũ hoặc bị validation từ chối |
| null | Có thể mang nghĩa xóa khóa, đặt null hoặc yêu cầu fallback tùy schema |
| false | Giá trị boolean hợp lệ để ghi đè true |
| 0 | Giá trị số thực sự; có thể hợp lệ hoặc bị từ chối theo miền giá trị |

Một chính sách dễ hiểu là: không khai báo nghĩa là không ghi đè; false và 0 là giá trị thực; null chỉ được dùng khi schema quy định rõ; chuỗi rỗng được kiểm tra theo từng khóa.

Tránh dùng biểu thức kiểu “giá trị hoặc mặc định” nếu biểu thức đó coi false, 0 hoặc chuỗi rỗng là không có giá trị. Ví dụ, retry_count: 0 có nghĩa là không thử lại; nếu chương trình tự thay 0 bằng default 2, hành vi sẽ khác với ý định của người chạy.

### 4.5. Cờ boolean trên CLI

Một cờ boolean thường cần ba trạng thái:

1. Không truyền cờ: không ghi đè giá trị ở nguồn thấp hơn.
2. Truyền --headless: chủ động đặt true.
3. Truyền --no-headless: chủ động đặt false.

Nếu parser tự gán false khi không có cờ, ứng dụng có thể vô tình ghi đè headless: true trong file. Cần giữ riêng trạng thái presence của tham số với giá trị boolean của nó.

## 5. Quy trình phân giải cấu hình

Nên có một thành phần chịu trách nhiệm nạp, hợp nhất, xác thực và công bố cấu hình hiệu lực. Tránh để từng test hoặc từng module tự đọc biến môi trường và áp dụng precedence theo cách riêng.

Một quy trình tham khảo:

1. Khởi tạo đối tượng từ giá trị mặc định.
2. Xác định tệp cấu hình và profile cần nạp.
3. Đọc tệp theo thứ tự đã công bố, kiểm tra cú pháp và schema.
4. Đọc các biến môi trường thuộc tiền tố được hỗ trợ.
5. Phân tích tham số CLI và nhận biết cờ nào thực sự được truyền.
6. Hợp nhất theo precedence và quy tắc merge.
7. Chuyển đổi kiểu dữ liệu và chuẩn hóa giá trị.
8. Kiểm tra miền giá trị và ràng buộc giữa các khóa.
9. Tạo cấu hình hiệu lực cho lần chạy.
10. Lưu snapshot đã làm sạch và chuyển cấu hình cho test runner.

Có thể mô tả quy tắc giải quyết một khóa bằng giả mã:

~~~text
resolve(key):
    if CLI explicitly provides key:
        return parsed CLI value
    if supported environment variable exists:
        return parsed environment value
    if selected config contains key:
        return config value
    return built-in default
~~~

Điểm quan trọng là kiểm tra “đã cung cấp khóa” thay vì chỉ kiểm tra giá trị có truthy hay không. Cờ --headless=false phải được nhận diện là giá trị đã cung cấp và có thể ghi đè true trong tệp.

Các hàm đọc và hợp nhất trong ví dụ là logic khái niệm, không phải API bắt buộc của một ngôn ngữ hay framework. Khi triển khai, cần dùng đúng thư viện cấu hình của dự án và xác minh thứ tự thực tế.

## 6. Xác thực cấu hình trước khi chạy

Cấu hình đúng cú pháp chưa chắc đúng về ý nghĩa. Ví dụ, timeout là số nguyên nhưng bằng số âm; số worker là số dương nhưng vượt khả năng runner; target có tên hợp lệ nhưng không nằm trong danh sách môi trường được phép.

Nên xác thực ở đầu lần chạy, trước khi tạo dữ liệu hoặc gọi dịch vụ.

### 6.1. Kiểm tra từng khóa

- workers là số nguyên dương và không vượt giới hạn runner.
- timeout_seconds là số dương trong miền cho phép.
- retry_count không âm và nằm trong giới hạn chính sách.
- target thuộc danh sách môi trường được hỗ trợ.
- browser thuộc danh sách browser đã cài trên runner.
- base_url có định dạng URL hợp lệ và dùng scheme được phép.
- Các tag phải tồn tại hoặc tuân theo quy ước đã công bố.
- Đường dẫn lưu artifact phải có quyền ghi.

### 6.2. Kiểm tra quan hệ giữa các khóa

Một số giá trị chỉ hợp lệ khi xét cùng nhau:

- min_timeout không lớn hơn max_timeout.
- workers không vượt giới hạn tài nguyên hoặc số slot runner.
- Target production có thể yêu cầu cờ xác nhận riêng và quyền đặc biệt.
- Suite performance phải có cấu hình tải và môi trường phù hợp.
- Chế độ ghi dữ liệu phải tương thích với cách tạo và làm sạch test data.

Nếu một điều kiện không hợp lệ, nên dừng trước khi chạy test và đưa ra thông báo chỉ rõ khóa, nguồn và lý do. Không nên âm thầm dùng fallback không rõ ràng vì có thể khiến test chạy nhầm môi trường.

### 6.3. Kiểm thử chính sách precedence

Có thể viết kiểm thử cho bộ hợp nhất cấu hình và kiểm thử tích hợp cho cách ứng dụng đọc nguồn thực tế. Các trường hợp cần bao phủ:

1. Chỉ có giá trị mặc định.
2. Tệp cấu hình ghi đè mặc định.
3. Biến môi trường ghi đè tệp.
4. CLI ghi đè biến môi trường.
5. Nhiều tệp được nạp theo đúng thứ tự.
6. Giá trị 0, false, chuỗi rỗng và null.
7. Danh sách và object lồng nhau.
8. Khóa sai chính tả, sai kiểu hoặc ngoài miền cho phép.
9. Biến môi trường không được hỗ trợ hoặc sai tiền tố.
10. CLI có tham số lặp lại hoặc cờ phủ định.
11. Tệp profile bắt buộc không tồn tại.
12. Secret được che trong thông báo lỗi và log.

Một test điển hình đặt cùng một khóa ở nhiều nguồn rồi xác nhận giá trị hiệu lực và nguồn thắng. Test khác xác nhận khóa không được cung cấp sẽ giữ giá trị từ nguồn ưu tiên thấp hơn.

## 7. Ghi nhận nguồn cấu hình để truy vết

Chỉ ghi giá trị cuối cùng đôi khi chưa đủ để điều tra. Nên lưu metadata cho biết mỗi khóa quan trọng đến từ đâu.

Ví dụ:

~~~text
run.target             = staging  (source: environment)
run.timeout_seconds    = 45       (source: command-line)
run.retry_count        = 0        (source: command-line)
run.browser            = chromium (source: config file)
artifacts.trace        = on-failure (source: built-in default)
~~~

Một snapshot cấu hình hữu ích nên gắn với:

- Revision hoặc commit của mã nguồn.
- Build và phiên bản test runner.
- Tên profile và các tệp cấu hình đã nạp.
- Các khóa hiệu lực quan trọng và nguồn của chúng.
- Các tag hoặc suite được chọn.
- Môi trường, browser, locale và múi giờ.
- Thời điểm chạy và mã pipeline/job.

Không cần lưu toàn bộ môi trường của tiến trình. Chỉ ghi các tên biến có ảnh hưởng đến lần chạy và giá trị không nhạy cảm đã được lọc. Với secret, chỉ ghi tên khóa hoặc trạng thái đã được cấp, tuyệt đối không ghi nội dung.

## 8. Bảo mật khi quản lý cấu hình

Cấu hình có thể chứa mật khẩu cơ sở dữ liệu, token API, khóa ký, chứng thư hoặc thông tin kết nối. Cần phân biệt cấu hình thông thường với secret:

- Cấu hình không nhạy cảm có thể được lưu trong tệp và quản lý phiên bản nếu phù hợp.
- Secret nên được cấp từ secret manager hoặc kho bí mật được nền tảng CI/CD hỗ trợ.
- Chỉ cấp secret cho job và môi trường cần thiết, với quyền tối thiểu.
- Không commit secret vào repository hoặc ghi chúng vào log, báo cáo, artifact và ảnh chụp.
- Che giá trị nhạy cảm trong thông báo lỗi và trang hiển thị cấu hình hiệu lực.
- Xoay vòng hoặc thu hồi secret khi nghi ngờ bị lộ.

CLI có thể có ưu tiên cao nhưng không phải nơi thích hợp để truyền secret. Biến môi trường cũng cần được bảo vệ vì tiến trình con, dump chẩn đoán hoặc log có thể làm lộ giá trị. Dùng nguồn cấu hình nào cũng không làm giảm yêu cầu bảo mật.

Ngoài secret, cần kiểm soát các cờ có tác động thật. Ví dụ, test chạy trên staging không nên vô tình dùng endpoint production chỉ vì một biến môi trường cũ còn sót. Nên dùng allowlist target và yêu cầu xác nhận rõ cho các hành động có thể tạo giao dịch hoặc thay đổi dữ liệu thật.

## 9. Giữ cấu hình nhất quán giữa máy cá nhân và CI/CD

Để kết quả có thể tái lập, nhóm cần kiểm soát các yếu tố làm thay đổi giá trị hiệu lực:

- Phiên bản ứng dụng, test runner và thư viện cấu hình.
- Tệp cấu hình được nạp, thứ tự nạp và revision hoặc checksum của tệp.
- Tên biến môi trường có ảnh hưởng đến lần chạy, không cần lưu giá trị secret.
- Tham số CLI sau khi loại bỏ nội dung nhạy cảm.
- Profile, target, locale, múi giờ và cờ tính năng.
- Phiên bản dữ liệu, cách khởi tạo và trạng thái môi trường.
- Quy tắc hợp nhất và validation của ứng dụng.

Máy cá nhân và CI nên dùng cùng một quy tắc hợp nhất. Khác biệt giữa hai nơi nên đến từ giá trị được khai báo rõ ràng, chẳng hạn target hoặc endpoint, thay vì do một nơi âm thầm đọc tệp cục bộ còn nơi kia không đọc.

Trong CI, nên khai báo cấu hình theo job hoặc môi trường, giữ log về revision và nguồn cấu hình, đồng thời không in toàn bộ biến môi trường. Nếu cần ghi đè tạm thời, hãy thể hiện rõ trong lệnh hoặc cấu hình job để người khác có thể tái hiện.

## 10. Ví dụ thực tế: chạy regression trên staging

Giả sử nhóm cần chạy regression cho luồng checkout trên staging.

Tệp cấu hình cơ sở:

~~~yaml
browser: chromium
timeout_seconds: 20
retry_count: 1
tags:
  - checkout
~~~

Tệp profile staging:

~~~yaml
target: staging
parallel_workers: 4
~~~

Biến môi trường do CI cấp:

~~~bash
TEST_BASE_URL=https://staging.example.test
TEST_TIMEOUT_SECONDS=30
~~~

Lệnh chạy do người vận hành khởi tạo:

~~~bash
test-runner run --timeout-seconds 45 --retry-count 0
~~~

Với quy ước mặc định < tệp < môi trường < CLI, giá trị hiệu lực là:

| Khóa | Giá trị hiệu lực | Nguồn thắng |
|---|---|---|
| browser | chromium | Tệp cấu hình cơ sở |
| target | staging | Tệp profile staging |
| base_url | URL staging do job cấp | Biến môi trường |
| timeout_seconds | 45 | CLI |
| retry_count | 0 | CLI |
| parallel_workers | 4 | Tệp profile staging |
| tags | checkout | Tệp cấu hình cơ sở |

Trước khi chạy, ứng dụng xác thực target được phép, URL thuộc staging, timeout hợp lệ, retry bằng 0 được chấp nhận và browser có sẵn trên runner. Báo cáo ghi nhận build, revision, profile staging, các khóa hiệu lực không nhạy cảm và nguồn thắng. Token hoặc thông tin xác thực được che.

Nếu kết quả trên máy cá nhân khác CI, nhóm có thể so sánh giá trị hiệu lực và nguồn của chúng. Ví dụ, một biến TEST_TIMEOUT_SECONDS cũ trên máy cá nhân có thể ghi đè timeout trong tệp. Nếu không ghi nhận nguồn, người điều tra dễ kết luận nhầm rằng test không ổn định.

## 11. Xử lý khi cấu hình không như mong đợi

Khi ứng dụng sử dụng một giá trị khác với dự kiến, hãy kiểm tra lần lượt:

1. Xác nhận đúng tiến trình, lệnh, thư mục làm việc và profile đang chạy.
2. Kiểm tra danh sách tệp thực tế được nạp và thứ tự nạp.
3. Kiểm tra biến môi trường có đúng tên, tiền tố và phạm vi tiến trình.
4. Xem tham số CLI sau khi shell xử lý dấu nháy và ký tự đặc biệt.
5. Kiểm tra quy tắc merge cho khóa lồng nhau, danh sách và null.
6. Xem giá trị hiệu lực cùng nguồn của từng khóa, với secret đã được che.
7. Xác thực kiểu dữ liệu và ràng buộc giữa các trường.
8. Tạo test nhỏ tái hiện xung đột giữa các nguồn để xác nhận quy tắc.

Không nên sửa ngay giá trị mặc định hoặc xóa biến môi trường khi chưa biết tiến trình nào đang dùng nó. Hãy xác định nguồn ghi đè trước, rồi sửa đúng tệp, biến hoặc lệnh khởi chạy.

## 12. Những sai lầm thường gặp

- **Cho rằng CLI luôn có ưu tiên cao nhất:** framework có thể dùng thứ tự khác hoặc không tự đọc CLI.
- **Nhầm thứ tự đọc với thứ tự ghi đè:** ứng dụng có thể phân tích CLI trước để chọn profile nhưng vẫn hợp nhất giá trị theo một chính sách khác.
- **Không ghi rõ thứ tự nạp nhiều tệp:** profile có thể ghi đè cấu hình cơ sở ngoài dự kiến.
- **Coi biến không tồn tại và chuỗi rỗng là giống nhau:** giá trị hợp lệ ở nguồn thấp hơn có thể bị xóa.
- **Dùng truthiness để kiểm tra giá trị:** 0 hoặc false bị thay bằng mặc định.
- **Không xác định cách hợp nhất danh sách:** suite có thể chạy thiếu hoặc thừa test.
- **Không kiểm tra khóa không được nhận diện:** lỗi chính tả có thể khiến cấu hình bị bỏ qua âm thầm.
- **Để máy cá nhân có biến môi trường cũ:** kết quả chạy khác CI dù cùng revision.
- **Truyền secret qua CLI hoặc ghi vào log:** thông tin xác thực có thể bị lộ.
- **Dùng fallback khi thiếu cấu hình bắt buộc:** ứng dụng có thể chạy nhầm môi trường hoặc endpoint.
- **Không lưu nguồn cấu hình:** nhóm không thể giải thích vì sao giá trị hiệu lực khác dự kiến.

Cấu hình có thể thay đổi phạm vi test, dữ liệu, môi trường và hành vi hệ thống. Vì vậy, cấu hình cần được review, kiểm thử và lưu dấu như một phần của lần chạy.

## Checklist quản lý thứ tự ưu tiên cấu hình

- [ ] Thứ tự ưu tiên giữa mặc định, tệp, môi trường và CLI được tài liệu hóa.
- [ ] Hành vi thực tế của framework hoặc thư viện đã được xác minh.
- [ ] Thứ tự nạp nhiều tệp và quy tắc merge được xác định.
- [ ] Quy tắc ánh xạ biến môi trường và tên khóa lồng nhau được thống nhất.
- [ ] Cách xử lý giá trị không tồn tại, rỗng, null, false và 0 được kiểm tra.
- [ ] Kiểu dữ liệu, đơn vị và miền giá trị được xác thực trước khi chạy.
- [ ] Danh sách, object lồng nhau và tham số CLI lặp lại có quy tắc rõ.
- [ ] Cấu hình bắt buộc không âm thầm fallback sang môi trường khác.
- [ ] Secret được cấp qua cơ chế bảo mật và không xuất hiện trong log.
- [ ] Giá trị hiệu lực và nguồn của cấu hình không nhạy cảm được lưu để truy vết.
- [ ] Test bao phủ xung đột giữa các nguồn và các trường hợp biên.
- [ ] Máy cá nhân và CI/CD dùng cùng quy tắc hợp nhất.
- [ ] Revision, profile, tệp cấu hình và điều kiện môi trường được ghi nhận cho lần chạy.

## Kết luận

Thứ tự ưu tiên xác định nguồn nào quyết định giá trị cuối cùng khi một khóa được khai báo ở nhiều nơi. Mô hình thường gặp là mặc định, tệp cấu hình, biến môi trường rồi tham số dòng lệnh, nhưng ứng dụng phải xác minh và công bố quy tắc thực tế của mình. Việc phân biệt thứ tự đọc, thứ tự ghi đè và cách hợp nhất giúp tránh hành vi bất ngờ. Khi cấu hình được xác thực, secret được bảo vệ và nguồn của giá trị hiệu lực được ghi nhận, các lần kiểm thử trên máy cá nhân và CI/CD sẽ dễ tái lập và truy vết hơn.

