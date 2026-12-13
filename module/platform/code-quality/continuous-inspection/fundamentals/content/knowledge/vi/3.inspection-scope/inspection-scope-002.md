# Phân biệt mã sản phẩm, mã kiểm thử và tài nguyên cấu hình

Một dự án phần mềm thường chứa nhiều loại tệp: mã chạy trong ứng dụng, mã kiểm thử, tệp cấu hình, script build, manifest triển khai và dữ liệu phục vụ kiểm thử. Nếu đưa tất cả vào cùng một phạm vi phân tích mà không phân loại, kết quả continuous inspection có thể gây hiểu nhầm. Coverage có thể bị tính trên sai tập mã, cảnh báo maintainability có thể đến từ fixture hoặc mã sinh tự động, còn các cấu hình triển khai quan trọng có thể bị bỏ qua vì nhóm loại trừ quá rộng.

Để đánh giá chất lượng mã liên tục có ý nghĩa, nhóm cần xác định **tệp nào thuộc mã sản phẩm, tệp nào thuộc mã kiểm thử và tệp nào là tài nguyên cấu hình**. Việc phân loại này quyết định cách công cụ phân tích áp dụng rule, tổng hợp coverage, duplication, complexity và trình bày issue. Nó cũng giúp nhóm theo dõi chất lượng mã mới đúng với phần thay đổi trong pull request.

## 1. Vì sao cần phân biệt phạm vi kiểm tra?

Ba nhóm tệp phục vụ những mục đích khác nhau:

- **Mã sản phẩm** triển khai hành vi mà người dùng, hệ thống khác hoặc tiến trình vận hành sử dụng.
- **Mã kiểm thử** tạo và xác minh các tình huống để chứng minh hành vi của phần mềm đáp ứng yêu cầu.
- **Tài nguyên cấu hình** khai báo cách ứng dụng, môi trường, hạ tầng hoặc pipeline được thiết lập và vận hành.

Chúng đều có thể chứa lỗi và đều cần được quản lý chất lượng, nhưng không phải chỉ số nào cũng áp dụng giống nhau. Ví dụ, coverage của kiểm thử thường đo mức độ thực thi trên mã sản phẩm; bản thân tệp kiểm thử không nên bị cộng vào mẫu số coverage của mã sản phẩm. Ngược lại, mã kiểm thử vẫn cần được xem xét về độ dễ đọc, độ tin cậy, tính ổn định và cách quản lý dữ liệu kiểm thử.

Tương tự, tệp cấu hình không nhất thiết có ý nghĩa như một tệp mã nguồn thông thường. Một tệp YAML có thể khai báo cấu hình ứng dụng, pipeline CI, quyền truy cập hạ tầng hoặc dữ liệu fixture. Nếu chỉ dựa vào phần mở rộng `.yml`, nhóm sẽ dễ phân loại sai. Cần xem xét vai trò thực tế của tệp và cách nó được sử dụng.

Phân loại chính xác giúp:

1. Áp dụng đúng bộ rule và bộ phân tích cho từng loại nội dung.
2. Tính coverage trên mã cần được kiểm thử, tránh làm sai lệch mẫu số.
3. Diễn giải duplication và complexity trong đúng ngữ cảnh.
4. Đưa cảnh báo tới đúng người chịu trách nhiệm, chẳng hạn lập trình viên ứng dụng, người viết test hoặc người quản lý hạ tầng.
5. Xây dựng quality gate có ý nghĩa cho thay đổi mới và tránh chặn pull request vì các chỉ số không phù hợp.

## 2. Nhận diện ba nhóm nội dung

| Nhóm | Mục đích chính | Ví dụ thường gặp | Trọng tâm kiểm tra |
| --- | --- | --- | --- |
| Mã sản phẩm (production code) | Thực thi hành vi của sản phẩm hoặc dịch vụ. | Controller, API handler, service, domain model, thư viện dùng khi chạy, giao diện ứng dụng, worker và job xử lý nền. | Lỗi tiềm ẩn, bảo mật, maintainability, complexity, duplication và coverage do kiểm thử tạo ra. |
| Mã kiểm thử (test code) | Kiểm chứng hành vi và phát hiện hồi quy. | Unit test, integration test, end-to-end test, test helper, mock, stub và test harness. | Độ rõ ràng của assertion, tính độc lập, độ ổn định, khả năng tái lập và chất lượng cấu trúc test. |
| Tài nguyên cấu hình (configuration resources) | Khai báo cách phần mềm hoặc môi trường được thiết lập. | YAML/JSON/TOML, application properties, feature flags, Dockerfile, manifest triển khai, Helm chart, Terraform và cấu hình CI. | Giá trị hợp lệ, cấu hình an toàn, quyền tối thiểu, cấu hình môi trường, secret, khả năng triển khai và rule chuyên biệt theo định dạng. |

Đây là cách phân loại theo **vai trò**, không phải danh sách phần mở rộng cố định. Cùng một ngôn ngữ có thể xuất hiện trong nhiều nhóm. Một tệp TypeScript có thể là mã giao diện sản phẩm hoặc test; một tệp YAML có thể là cấu hình triển khai hoặc dữ liệu đầu vào của test.

### 2.1. Mã sản phẩm

Mã sản phẩm là phần mã được đóng gói, triển khai hoặc thực thi để cung cấp chức năng của hệ thống. Nó có thể chạy trên server, trình duyệt, thiết bị, môi trường batch hoặc một dịch vụ nền.

Ví dụ:

- API nhận yêu cầu và trả kết quả cho client.
- Hàm tính giá, áp dụng chính sách hoặc xử lý quy tắc nghiệp vụ.
- Thành phần xác thực, phân quyền và truy cập dữ liệu.
- Giao diện hiển thị và tương tác với người dùng.
- Worker nhận message từ queue và thực hiện tác vụ nền.
- Thư viện nội bộ được đóng gói cùng ứng dụng và được gọi khi chạy.

Khi phân tích mã sản phẩm, nhóm thường quan tâm đến các vấn đề sau:

- **Correctness:** luồng xử lý có thể tạo ra kết quả sai, bỏ sót trường hợp hoặc xử lý ngoại lệ không an toàn không?
- **Security:** dữ liệu đầu vào có được xác thực, quyền truy cập có được kiểm tra và thông tin nhạy cảm có được bảo vệ không?
- **Maintainability:** tên gọi, cấu trúc và trách nhiệm của thành phần có dễ hiểu và thay đổi không?
- **Complexity:** hàm hoặc thành phần có quá nhiều nhánh, điều kiện lồng nhau hay trách nhiệm không?
- **Duplication:** cùng một quy tắc nghiệp vụ có bị triển khai lặp lại ở nhiều nơi không?
- **Coverage:** các đường đi quan trọng có được kiểm thử thực thi và xác minh không?

Không phải mọi tệp nằm trong thư mục `src` đều chắc chắn là mã sản phẩm. Một dự án có thể đặt script tạo fixture hoặc công cụ phát triển trong `src/tools`. Ngược lại, mã sản phẩm đôi khi nằm trong thư mục `functions`, `services`, `web` hoặc `packages`. Nhóm cần xác định vai trò và cấu hình phạm vi theo cấu trúc thực tế của repository.

### 2.2. Mã kiểm thử

Mã kiểm thử mô tả cách tạo điều kiện chạy và xác minh hành vi. Nó có thể gọi trực tiếp hàm sản phẩm, khởi tạo dịch vụ phụ thuộc, tạo dữ liệu thử nghiệm, giả lập hệ thống bên ngoài hoặc điều khiển trình duyệt.

Các dạng phổ biến:

- **Unit test:** kiểm tra một hàm hoặc đơn vị nhỏ với các phụ thuộc được kiểm soát.
- **Integration test:** kiểm tra tương tác giữa nhiều thành phần, chẳng hạn ứng dụng với cơ sở dữ liệu hoặc message broker.
- **End-to-end test:** kiểm tra luồng người dùng qua nhiều lớp của hệ thống.
- **Contract test:** kiểm tra giao kèo giữa các dịch vụ hoặc giữa client và API.
- **Test helper và fixture:** hỗ trợ tạo đối tượng, dữ liệu và môi trường cho các ca kiểm thử.

Mã kiểm thử cũng là mã cần được bảo trì. Một test có thể có assertion yếu, phụ thuộc thứ tự chạy, dùng thời gian thực không ổn định, chia sẻ trạng thái giữa các ca hoặc che giấu lỗi bằng mock quá rộng. Những vấn đề đó làm giảm độ tin cậy của phản hồi CI.

Vì vậy, không nên mặc định loại trừ toàn bộ test khỏi phân tích tĩnh. Công cụ có thể áp dụng rule phù hợp cho test code, ví dụ phát hiện assertion không hiệu lực, test quá phức tạp hoặc phụ thuộc không cần thiết. Tuy nhiên, khi tổng hợp coverage cho sản phẩm, cần tách mã kiểm thử khỏi tập mã được đo để tránh việc chính test code làm tăng tỷ lệ coverage của ứng dụng.

Một số chỉ số có thể được tính riêng cho test code hoặc được công cụ bỏ qua tùy cấu hình. Nhóm cần kiểm tra cách công cụ đang dùng xử lý test files, test coverage, duplication và issue trước khi đặt ngưỡng quality gate.

### 2.3. Tài nguyên cấu hình

Tài nguyên cấu hình cung cấp giá trị và quy tắc để ứng dụng hoặc môi trường hoạt động. Nội dung có thể là khai báo đơn giản hoặc có khả năng thay đổi đáng kể hành vi và mức độ an toàn của hệ thống.

Ví dụ:

- `application.yml`, `application.properties` hoặc tệp tương đương khai báo cấu hình ứng dụng.
- Tệp JSON/TOML định nghĩa endpoint, feature flag hoặc tham số chạy.
- YAML của pipeline mô tả các job build, test, scan và deploy.
- Dockerfile, Kubernetes manifest và Helm chart mô tả môi trường triển khai.
- Terraform hoặc cấu hình Infrastructure as Code mô tả tài nguyên hạ tầng và quyền truy cập.
- Tệp cấu hình lint, formatter, compiler và test runner.

Các tệp này có thể ảnh hưởng trực tiếp tới hành vi sản phẩm. Một cấu hình sai có thể mở quyền truy cập quá rộng, bật nhầm tính năng, trỏ tới sai dịch vụ, triển khai sai môi trường hoặc bỏ qua bước kiểm tra bảo mật. Vì vậy, “không phải mã sản phẩm” không có nghĩa là “không cần kiểm tra”.

Tuy nhiên, coverage và complexity của mã nguồn thường không phải thước đo phù hợp cho một tệp khai báo thuần túy. Thay vào đó, nên dùng kiểm tra schema, kiểm tra cú pháp, policy-as-code, phân tích bảo mật cấu hình, kiểm tra secret và xác thực cấu hình trong môi trường phù hợp. Một số tệp cấu hình có ngôn ngữ biểu thức hoặc logic điều khiển; khi đó có thể cần rule chuyên biệt cho định dạng ấy.

Không đưa secret thật vào repository hoặc báo cáo phân tích. Nên lưu mẫu cấu hình với giá trị giả hoặc biến môi trường được mô tả rõ; hệ thống triển khai lấy secret từ kho lưu trữ bí mật phù hợp. Tệp mẫu vẫn cần được kiểm tra để tránh vô tình đưa token, mật khẩu hoặc khóa truy cập vào mã nguồn.

## 3. Phân loại theo vai trò, không chỉ theo thư mục hay phần mở rộng

Tên thư mục và phần mở rộng là tín hiệu hữu ích, nhưng không đủ để kết luận. Trước khi cấu hình scanner, hãy hỏi ba câu:

1. Tệp này có được đóng gói hoặc thực thi để cung cấp chức năng của sản phẩm không?
2. Tệp này chỉ được dùng để tạo, chạy hoặc xác minh kiểm thử không?
3. Tệp này khai báo cách ứng dụng, pipeline hoặc hạ tầng được cấu hình không?

Nếu một tệp có nhiều vai trò, cần xác định vai trò chính trong pipeline và quy ước phân loại rõ ràng. Ví dụ, một thư viện helper được dùng trong ứng dụng thật là mã sản phẩm dù test cũng import nó. Một mock server chỉ chạy trong test là test code. Một script migration chạy trong quy trình phát hành có thể là mã vận hành cần phân tích như mã thực thi; nó không nên bị xếp chung với fixture chỉ vì cùng nằm trong thư mục `scripts`.

### Một cấu trúc repository minh họa

```text
project/
  src/
    main/                 # Mã sản phẩm
      api/
      domain/
      services/
    test/                 # Mã kiểm thử
      unit/
      integration/
      fixtures/
  config/                 # Tài nguyên cấu hình
    application.yml
    feature-flags.json
  deploy/                 # Cấu hình triển khai và hạ tầng
    Dockerfile
    kubernetes/
    terraform/
  ci/                     # Pipeline và script CI
  scripts/                # Phải phân loại từng script theo vai trò
  generated/              # Mã sinh tự động
  vendor/                 # Mã phụ thuộc bên ngoài được vendoring
  build/                  # Đầu ra build
```

Đây chỉ là ví dụ tổ chức. Một dự án có thể đặt test bên cạnh mã sản phẩm, chẳng hạn `user.ts` và `user.test.ts` cùng thư mục. Cách tổ chức nào cũng được nếu scanner nhận diện đúng source và test, nhóm có quy ước rõ và kết quả phân tích nhất quán.

### Các trường hợp dễ nhầm

| Tệp hoặc thư mục | Phân loại gợi ý | Cách quyết định |
| --- | --- | --- |
| `src/main/OrderService.java` | Mã sản phẩm | Được đóng gói và thực thi trong ứng dụng. |
| `src/test/OrderServiceTest.java` | Mã kiểm thử | Tạo tình huống và xác minh `OrderService`. |
| `testdata/orders.json` | Dữ liệu kiểm thử | Chỉ dùng làm đầu vào test; không phải mã test hay cấu hình chạy sản phẩm. |
| `config/application.yml` | Tài nguyên cấu hình | Điều khiển hành vi ứng dụng theo môi trường. |
| `.github/workflows/ci.yml` | Cấu hình CI | Điều khiển pipeline build, test và kiểm tra chất lượng. |
| `deploy/terraform/main.tf` | Cấu hình hạ tầng dạng mã | Mô tả tài nguyên và quyền trên hạ tầng; cần công cụ kiểm tra phù hợp. |
| `scripts/release.py` | Mã vận hành | Thực thi quy trình phát hành; đánh giá bằng rule cho ngôn ngữ và rủi ro của script. |
| `generated/ApiClient.java` | Mã sinh tự động | Xác định nguồn sinh và cách kiểm tra đầu ra; tránh để issue lặp từ mã không được sửa trực tiếp. |
| `vendor/library/` | Mã phụ thuộc bên ngoài | Thường loại khỏi chỉ số chất lượng của mã do nhóm sở hữu; quản lý rủi ro bằng dependency và license scanning. |

Lưu ý rằng dữ liệu fixture không đồng nghĩa với cấu hình. `orders.json` có thể chứa dữ liệu đầu vào cho test, còn `application.yml` có thể quyết định endpoint hoặc feature flag của ứng dụng. Cả hai đều là dữ liệu có cấu trúc, nhưng mục đích và cách kiểm tra khác nhau.

## 4. Phạm vi phân tích ảnh hưởng tới chỉ số như thế nào?

Khi phân loại source và test, công cụ có thể áp dụng rule, tính chỉ số và tổng hợp kết quả theo các tập tệp khác nhau. Cấu hình sai làm cho số liệu mất ý nghĩa ngay cả khi pipeline chạy thành công.

### 4.1. Coverage

Coverage trả lời câu hỏi: phần mã sản phẩm nào đã được thực thi trong lần chạy kiểm thử? Báo cáo coverage do test runner tạo ra thường ghi nhận các dòng, câu lệnh hoặc nhánh của mã được kiểm thử. Công cụ phân tích kết hợp báo cáo với source tương ứng để tính chỉ số.

Nếu test files bị nhận nhầm là source, hoặc đường dẫn báo cáo không khớp với source, kết quả coverage có thể sai hoặc thiếu. Nếu mã sản phẩm bị loại khỏi phạm vi, mẫu số giảm và tỷ lệ có thể trông cao hơn thực tế. Nếu test code bị đưa vào mẫu số, tỷ lệ có thể thấp bất thường dù phần sản phẩm được kiểm thử tốt.

Hãy xác minh ba điểm: tập mã sản phẩm được đo, tập test tạo báo cáo và việc ánh xạ báo cáo về đúng revision của source. Coverage không thay thế assertion có ý nghĩa; một test chạy qua dòng mã nhưng không kiểm tra kết quả vẫn có thể tạo coverage mà không chứng minh hành vi đúng.

### 4.2. Duplication

Duplication cho biết các đoạn nội dung tương tự hoặc lặp lại theo cách nhận diện của công cụ. Mã sản phẩm lặp có thể làm một quy tắc nghiệp vụ phải sửa ở nhiều nơi. Test code lặp cũng gây chi phí bảo trì, nhưng mức độ và cách xử lý có thể khác: đôi khi các test có cấu trúc tương tự là hợp lý, đôi khi nên tạo helper để giảm lặp mà vẫn giữ ý nghĩa từng ca kiểm thử.

Fixture lớn, mã sinh tự động hoặc thư viện vendor có thể làm số liệu duplication tăng mạnh mà không phản ánh vấn đề trong mã do nhóm viết. Cần quyết định có đưa các nhóm này vào chỉ số hay không, ghi rõ lý do và duy trì chính sách nhất quán. Đừng loại trừ toàn bộ test hoặc toàn bộ cấu hình chỉ để giảm phần trăm duplication.

### 4.3. Complexity

Complexity hữu ích nhất khi áp dụng cho logic có luồng điều khiển và cần được con người bảo trì. Một hàm nghiệp vụ có nhiều nhánh điều kiện là ứng viên để xem xét; một tệp JSON chỉ chứa giá trị khai báo thường không có ý nghĩa complexity tương tự.

Test code cũng có thể phức tạp. Một test chứa nhiều bước thiết lập, điều kiện và assertion có thể khó hiểu hoặc khó chẩn đoán khi thất bại. Tuy nhiên, cách diễn giải complexity của test cần tính tới cấu trúc của framework và helper. Với tài nguyên cấu hình, hãy dùng rule chuyên biệt cho schema, biểu thức, quyền và giá trị thay vì áp dụng máy móc ngưỡng complexity của mã sản phẩm.

### 4.4. Issue và quality gate

Issue cần được gắn với loại tệp và phạm vi chịu trách nhiệm. Một lỗi trong logic sản phẩm có thể cần chặn merge; một lỗi trong test làm test không đáng tin cũng có thể cần xử lý; một cấu hình quyền truy cập nguy hiểm có thể cần mức ưu tiên rất cao. Ngược lại, cảnh báo style trong fixture có thể không có cùng tác động với cảnh báo trong luồng xử lý thanh toán.

Quality gate nên kiểm tra những điều kiện phù hợp với chính sách của dự án. Ví dụ, gate cho mã mới có thể yêu cầu không có issue nghiêm trọng mới trong mã sản phẩm, coverage đạt ngưỡng trên mã sản phẩm mới và các kiểm tra bảo mật cấu hình bắt buộc phải thành công. Điều kiện dành cho test code và tài nguyên cấu hình có thể được đánh giá qua job hoặc bộ rule tương ứng.

Không giả định mọi công cụ đều hỗ trợ gate riêng cho từng loại tệp. Nếu công cụ chỉ cung cấp một kết quả tổng hợp, hãy thiết kế pipeline và báo cáo sao cho người review vẫn nhìn thấy nguồn gốc của điều kiện thất bại.

## 5. Cách thiết lập phạm vi kiểm tra

Một quy trình thực tế có thể triển khai theo các bước sau:

### Bước 1: Lập bản đồ repository

Liệt kê các thư mục và nhóm tệp chính. Đánh dấu đâu là source sản phẩm, test, cấu hình, script vận hành, dữ liệu fixture, mã sinh tự động, dependency bên ngoài và đầu ra build. Trao đổi với người sở hữu thành phần khi tên thư mục không thể hiện rõ mục đích.

### Bước 2: Xác định quyền sở hữu và mục tiêu kiểm tra

Với mỗi nhóm, ghi rõ nhóm chịu trách nhiệm, rủi ro cần phát hiện và loại kiểm tra phù hợp. Mã sản phẩm cần kiểm tra hành vi, bảo mật và maintainability; test code cần kiểm tra độ tin cậy của test; cấu hình cần kiểm tra schema, policy và giá trị nhạy cảm.

### Bước 3: Khai báo source và test rõ ràng

Trong scanner, khai báo chính xác tập mã sản phẩm và tập mã kiểm thử theo cơ chế mà công cụ hỗ trợ. Nếu test nằm cạnh source, dùng pattern hoặc metadata để nhận diện test files. Không dựa vào một quy tắc chung như “mọi tệp trong `src` là source” khi repository có nhiều loại nội dung.

### Bước 4: Chọn bộ phân tích cho tài nguyên cấu hình

Xác định định dạng nào được công cụ phân tích chính hỗ trợ và định dạng nào cần scanner bổ sung. Có thể dùng schema validation cho YAML/JSON, policy-as-code cho hạ tầng, secret scanning cho dữ liệu nhạy cảm và kiểm tra workflow cho pipeline. Lưu kết quả ở dạng CI có thể hiển thị và chặn khi vi phạm chính sách quan trọng.

### Bước 5: Xử lý generated, vendor, build và fixture

Mã sinh tự động, thư viện bên ngoài và đầu ra build thường không nên làm nhiễu chỉ số chất lượng của mã nhóm trực tiếp bảo trì. Xác định cách loại trừ hoặc phân tích riêng dựa trên khả năng chỉnh sửa và trách nhiệm sở hữu. Với mã sinh, cần kiểm tra template hoặc generator và xác nhận đầu ra được tạo đúng. Với dependency, dùng kiểm tra lỗ hổng, phiên bản và license phù hợp.

Fixture cần được xem xét theo nội dung: fixture chỉ là dữ liệu có thể không cần phân tích như mã, nhưng fixture chứa cấu hình bảo mật hoặc biểu thức có thể thực thi cần được kiểm tra bằng rule phù hợp. Không loại trừ toàn bộ thư mục test data nếu trong đó có tệp mang rủi ro cấu hình.

### Bước 6: Chạy thử và đối chiếu kết quả

Chạy phân tích trên một nhánh đại diện. Kiểm tra số lượng source và test được nhận diện, danh sách file bị loại trừ, coverage, duplication và issue. Chọn một vài tệp đã biết để xác nhận chúng xuất hiện đúng nhóm. Nếu kết quả khác kỳ vọng, sửa pattern hoặc quy ước trước khi đưa vào quality gate bắt buộc.

### Bước 7: Ghi lại quy ước và duy trì

Tài liệu hóa cách phân loại, chủ sở hữu, pattern và lý do loại trừ. Khi repository đổi cấu trúc hoặc thêm loại tài nguyên mới, cập nhật cấu hình và kiểm tra lại. Quy ước nên được review như một phần của thay đổi build và CI vì nó ảnh hưởng trực tiếp tới kết quả quality gate.

## 6. Ví dụ cấu hình phạm vi ở mức khái niệm

Đoạn YAML dưới đây minh họa cách mô tả nhóm tệp và mục đích kiểm tra. Đây là cấu hình minh họa, không phải cú pháp của một scanner cụ thể:

```yaml
inspection:
  product_code:
    paths:
      - src/main
      - web/src
    checks:
      - static_analysis
      - security_rules
      - coverage_from_tests

  test_code:
    paths:
      - src/test
      - web/**/*.test.ts
    checks:
      - test_code_quality
      - test_execution
    coverage_target: product_code

  configuration:
    paths:
      - config
      - deploy
      - .github/workflows
    checks:
      - syntax_and_schema
      - configuration_security
      - secret_detection

  separate_or_exclude_from_product_metrics:
    - generated
    - vendor
    - build
```

Khi chuyển ý tưởng này sang công cụ thật, cần dùng đúng thuộc tính, pattern và giới hạn của phiên bản scanner đang triển khai. Ví dụ, một số công cụ có thuộc tính riêng để khai báo source, test, source exclusions, test inclusions và coverage exclusions. Các thuộc tính này có tác động khác nhau; loại một tệp khỏi coverage không nhất thiết đồng nghĩa loại nó khỏi phân tích issue. Hãy đọc kết quả scanner để xác minh tác động thực tế của từng cấu hình.

## 7. Ví dụ thực tế: phân loại một thay đổi trong pull request

Giả sử pull request thêm chức năng tạo hóa đơn và cập nhật cách triển khai dịch vụ. Thay đổi gồm:

- `src/main/BillingService.ts`: tính tổng tiền và thuế — mã sản phẩm.
- `src/test/BillingService.test.ts`: kiểm tra hóa đơn hợp lệ, giảm giá và dữ liệu biên — mã kiểm thử.
- `config/application.yml`: thêm tham số bật/tắt chức năng — tài nguyên cấu hình ứng dụng.
- `deploy/kubernetes/billing.yaml`: khai báo biến môi trường và quyền của service account — tài nguyên triển khai.
- `testdata/billing-cases.json`: bộ dữ liệu đầu vào — fixture kiểm thử.

Kết quả inspection nên được đọc theo từng nhóm:

1. Với `BillingService.ts`, xem issue về logic tính tiền, bảo mật, complexity và coverage do test tạo ra.
2. Với `BillingService.test.ts`, xem test có xác minh đúng kết quả, có phụ thuộc thứ tự chạy và có đủ ổn định không. Coverage của ứng dụng được ghi nhận trên `BillingService.ts`.
3. Với `application.yml`, xác minh schema, giá trị mặc định và việc bật chức năng theo môi trường có đúng chính sách không.
4. Với `billing.yaml`, kiểm tra quyền của service account, biến môi trường và các thiết lập triển khai bằng rule cấu hình hoặc công cụ IaC phù hợp.
5. Với `billing-cases.json`, xác minh dữ liệu đúng schema và không chứa thông tin thật nhạy cảm. Không cộng dữ liệu này vào coverage của mã sản phẩm.

Giả sử test chạy thành công nhưng coverage mã mới chỉ đạt 68%, đồng thời scanner cấu hình phát hiện service account được cấp quyền rộng hơn nhu cầu. Hai kết quả cần được xử lý theo hai hướng: bổ sung kiểm thử có assertion cho các nhánh nghiệp vụ còn thiếu và thu hẹp quyền triển khai. Chỉ khi các điều kiện bắt buộc của dự án đều đạt, pull request mới đủ cơ sở để merge.

## 8. Những lỗi phân loại và cấu hình thường gặp

**Đưa test code vào source:** coverage và số liệu chất lượng của mã sản phẩm bị sai. Hãy khai báo test scope riêng và kiểm tra danh sách tệp scanner nhận diện.

**Loại toàn bộ test khỏi phân tích:** issue trong test helper hoặc assertion yếu không được phát hiện. Hãy giữ test trong phân tích phù hợp, đồng thời tách chúng khỏi mẫu số coverage của sản phẩm.

**Loại toàn bộ YAML/JSON:** pipeline, cấu hình ứng dụng và manifest triển khai có thể chứa lỗi quan trọng nhưng không được kiểm tra. Hãy phân loại theo mục đích và dùng scanner hỗ trợ định dạng tương ứng.

**Coi mọi script là mã sản phẩm:** script chỉ dùng cho phát triển, test hoặc phát hành có mục đích và chủ sở hữu khác nhau. Hãy xác định script được thực thi ở đâu và đánh giá theo rủi ro thực tế.

**Loại trừ quá rộng bằng pattern:** một pattern như `**/*.yml` có thể vô tình bỏ qua workflow CI hoặc cấu hình bảo mật. Hãy xem danh sách file bị loại trừ sau mỗi thay đổi cấu hình.

**Để generated hoặc vendor làm nhiễu dashboard:** issue lặp lại ở mã không được nhóm trực tiếp bảo trì khiến người phát triển khó ưu tiên. Hãy tách hoặc loại chúng khỏi chỉ số phù hợp, đồng thời kiểm tra generator và dependency bằng cơ chế riêng.

**Nhầm coverage exclusion với analysis exclusion:** bỏ tệp khỏi coverage không nhất thiết bỏ tệp khỏi phân tích tĩnh. Trước khi thay đổi, xác định mục tiêu là điều chỉnh chỉ số nào và xác minh báo cáo sau khi chạy.

**Không ghi lý do loại trừ:** người khác không biết một thư mục bị bỏ qua vì được sinh tự động, chứa dependency hay chỉ là dữ liệu. Hãy ghi chú phạm vi, chủ sở hữu và cách kiểm soát rủi ro thay thế.

## 9. Checklist xác nhận phạm vi inspection

Trước khi đưa cấu hình phạm vi vào CI bắt buộc, hãy xác nhận:

- [ ] Mã sản phẩm được nhận diện đúng, kể cả khi không nằm trong thư mục `src` quen thuộc.
- [ ] Mã kiểm thử được tách khỏi source để coverage phản ánh đúng mã sản phẩm.
- [ ] Test code vẫn được kiểm tra các vấn đề ảnh hưởng tới độ tin cậy và khả năng bảo trì.
- [ ] Tài nguyên cấu hình quan trọng được kiểm tra bằng rule hoặc công cụ phù hợp với định dạng.
- [ ] Fixture được phân biệt với cấu hình ứng dụng và không chứa dữ liệu nhạy cảm thật.
- [ ] Generated, vendor và build output được xử lý theo chính sách có lý do rõ ràng.
- [ ] Các pattern inclusion/exclusion không vô tình bỏ qua pipeline, cấu hình bảo mật hoặc script vận hành.
- [ ] Báo cáo coverage được tạo từ đúng commit và ánh xạ tới đúng source.
- [ ] Issue và chỉ số đã được kiểm tra trên một pull request đại diện trước khi áp dụng quality gate.
- [ ] Quy ước phân loại có chủ sở hữu và được cập nhật khi repository thay đổi.

Khi ba nhóm nội dung được nhận diện đúng, continuous inspection có thể đưa ra phản hồi phù hợp với vai trò của từng tệp: mã sản phẩm được đánh giá về hành vi và khả năng bảo trì, mã kiểm thử được đánh giá về độ tin cậy của bằng chứng, còn tài nguyên cấu hình được kiểm tra về tính hợp lệ và rủi ro vận hành. Nhờ đó, coverage, duplication, complexity và issue trở thành dữ liệu hữu ích để quyết định chất lượng của từng thay đổi.
