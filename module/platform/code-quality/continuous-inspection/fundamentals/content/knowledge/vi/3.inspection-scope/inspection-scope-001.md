# Xác định repository, dự án, mô-đun, ngôn ngữ và nhánh cần phân tích

Trước khi chạy phân tích chất lượng mã liên tục, nhóm cần xác định chính xác phần mã mà công cụ sẽ đọc và đánh giá. Phạm vi phân tích bao gồm repository, dự án, mô-đun, ngôn ngữ, thư mục mã nguồn, thư mục kiểm thử và nhánh hoặc revision được kiểm tra. Nếu phạm vi sai, kết quả có thể thiếu tệp, tính trùng mã, bỏ sót vấn đề hoặc áp dụng nhầm quality profile và quality gate.

Trong module **Continuous Inspection Fundamentals**, việc xác định phạm vi là bước nền để tích hợp đánh giá chất lượng vào commit, pull request (PR) và CI. Phạm vi rõ ràng giúp nhóm theo dõi chất lượng mã mới, đọc đúng coverage, duplication và complexity, đồng thời biết nhóm mã nào chịu trách nhiệm xử lý một cảnh báo.

## 1. Phạm vi phân tích là gì và vì sao cần xác định trước?

Phạm vi phân tích (analysis scope) là tập hợp các tệp và revision được đưa vào một lần phân tích, cùng với cách công cụ phân loại những tệp đó. Phạm vi thường trả lời các câu hỏi:

- Mã nằm trong repository nào và thư mục gốc nào?
- Đâu là dự án hoặc mô-đun cần kiểm tra?
- Những ngôn ngữ nào xuất hiện trong phạm vi đó?
- Thư mục và loại tệp nào là mã nguồn sản phẩm, mã kiểm thử, mã sinh tự động hoặc dependency bên thứ ba?
- Công cụ cần phân tích nhánh nào, commit nào, hoặc phần thay đổi nào của PR?
- Revision nền nào được dùng để xác định mã mới?

Các quyết định này tác động trực tiếp đến kết quả. Ví dụ, nếu thư mục chứa mã kiểm thử bị phân loại thành mã nguồn sản phẩm, các chỉ số có thể phản ánh sai mục đích của mã. Nếu một thư mục generated code bị đưa vào phân tích như mã do nhóm viết, báo cáo có thể chứa rất nhiều cảnh báo khó xử lý. Nếu CI phân tích nhầm nhánh hoặc thiếu lịch sử Git, công cụ có thể so sánh mã mới không chính xác.

Phạm vi cần đủ rộng để bao phủ mã mà nhóm chịu trách nhiệm, nhưng cũng cần đủ rõ để loại đúng các tệp không thuộc đối tượng đánh giá. Việc loại trừ phải có lý do và được ghi nhận; loại trừ quá rộng có thể che khuất vấn đề chất lượng thực sự.

## 2. Phân biệt repository, dự án và mô-đun

Ba khái niệm này liên quan nhưng không đồng nhất. Hiểu đúng cấu trúc giúp chọn đúng thư mục gốc và tránh cấu hình một lần phân tích bao phủ quá nhiều hoặc quá ít mã.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Repository | Kho Git lưu mã nguồn và lịch sử thay đổi | `customer-platform` |
| Dự án (project) | Sản phẩm hoặc đơn vị phần mềm được phát triển, build và phát hành | Nền tảng quản lý khách hàng |
| Mô-đun (module) | Thành phần có ranh giới chức năng hoặc build bên trong dự án | `customer-api`, `customer-web`, `shared-library` |

Một repository có thể chứa một dự án đơn giản, nhiều dự án độc lập hoặc một dự án lớn gồm nhiều mô-đun. Ngược lại, một sản phẩm cũng có thể được chia qua nhiều repository. Vì vậy, không nên suy ra ranh giới phân tích chỉ từ tên repository.

### 2.1. Xác định repository và thư mục gốc

Thư mục gốc (repository root) thường là nơi có thư mục `.git` hoặc là thư mục làm việc mà CI checkout. Đây là điểm tham chiếu để hiểu đường dẫn tương đối, cấu trúc thư mục và lịch sử Git.

Một số lệnh giúp xác minh repository trong môi trường phát triển:

```bash
git rev-parse --show-toplevel
git status --short --branch
git remote -v
git rev-parse HEAD
```

Các lệnh trên lần lượt cho biết đường dẫn gốc, trạng thái và nhánh hiện tại, remote được cấu hình và mã commit hiện tại. Trên CI, cần kiểm tra checkout có thực sự lấy đúng repository và revision dự kiến hay không. Đừng dựa vào tên thư mục workspace vì runner có thể đặt tên thư mục khác giữa các lần chạy.

Nếu CI checkout một repository vào thư mục con của workspace lớn hơn, hãy xác định rõ thư mục nào là project base directory mà công cụ phân tích sử dụng. Đường dẫn nguồn, test, báo cáo coverage và file cấu hình phải được tính theo cùng quy ước.

### 2.2. Xác định ranh giới dự án

Ranh giới dự án nên phản ánh cách nhóm phát triển, build, kiểm thử và chịu trách nhiệm về phần mềm. Có thể dựa vào:

- Tệp cấu hình build hoặc workspace, chẳng hạn `pom.xml`, `settings.gradle`, `build.gradle`, `package.json`, solution file hoặc cấu hình workspace tương ứng.
- Ranh giới phát hành: thành phần nào được đóng gói hoặc triển khai cùng nhau?
- Ranh giới trách nhiệm: nhóm nào sở hữu mã, review thay đổi và xử lý cảnh báo?
- Quan hệ dependency: mô-đun nào phụ thuộc vào mô-đun nào?
- Cấu trúc CI: thành phần nào được build/test cùng nhau và có thể phân tích độc lập?

Không nhất thiết mỗi thư mục phải là một project riêng. Nếu tách quá nhỏ, nhóm có thể mất ngữ cảnh dependency và khó tổng hợp chỉ số ở cấp sản phẩm. Nếu gộp quá rộng, kết quả có thể khó gán chủ sở hữu và thời gian phân tích tăng lên. Hãy chọn ranh giới có ý nghĩa với cách dự án được phát triển và quản lý.

### 2.3. Nhận diện mô-đun trong repository nhiều thành phần

Ví dụ một repository dạng monorepo:

```text
customer-platform/
├── services/
│   ├── customer-api/
│   │   ├── src/
│   │   └── tests/
│   └── billing-api/
│       ├── src/
│       └── tests/
├── web/
│   ├── customer-portal/
│   └── admin-portal/
├── libraries/
│   └── shared-contracts/
├── build-tools/
└── README.md
```

Trong cấu trúc này, nhóm có thể phân tích toàn repository để có cái nhìn tổng thể, hoặc tổ chức các project phân tích theo thành phần như `customer-api`, `billing-api`, `customer-portal` và `admin-portal`. Quyết định phụ thuộc vào khả năng phân tích đa ngôn ngữ, cách quản lý project của công cụ, mức độ chia sẻ thư viện và nhu cầu báo cáo.

Nếu phân tích từng mô-đun riêng, cần thống nhất cách xử lý mã dùng chung. Một thư viện có thể thuộc project riêng và được các mô-đun tiêu thụ; hoặc có thể được tính trong phạm vi project lớn. Tránh phân tích cùng một tệp như mã sở hữu độc lập trong nhiều project nếu công cụ hoặc quy trình báo cáo không hỗ trợ cách tính đó, vì có thể làm sai số liệu tổng hợp và gây khó khăn khi xử lý issue.

## 3. Xác định ngôn ngữ và công cụ phân tích phù hợp

Một dự án có thể chứa nhiều ngôn ngữ. Ví dụ, backend dùng Java, giao diện dùng TypeScript, script triển khai dùng Python và cấu hình hạ tầng dùng YAML. Công cụ cần nhận diện đúng ngôn ngữ của từng tệp để áp dụng parser, rule và quality profile tương ứng.

Không nên xác định ngôn ngữ chỉ dựa vào tên project hoặc framework. Hãy kiểm kê tệp thực tế trong phạm vi, xác định ngôn ngữ chính, ngôn ngữ phụ và loại tệp cấu hình. Cần phân biệt mã có thể phân tích tĩnh với tài liệu, dữ liệu, file sinh tự động hoặc dependency đã đóng gói.

### 3.1. Lập bản đồ ngôn ngữ theo thư mục

Ví dụ:

| Đường dẫn | Nội dung | Cách phân loại dự kiến |
|---|---|---|
| `services/customer-api/src/main/java/` | Mã backend Java | Mã nguồn sản phẩm, profile Java |
| `services/customer-api/src/test/java/` | Unit/integration test Java | Mã kiểm thử |
| `web/customer-portal/src/` | TypeScript và CSS | Mã giao diện; dùng analyzer tương ứng |
| `scripts/` | Script Python hoặc shell | Phân tích nếu thuộc phạm vi và có rule phù hợp |
| `deploy/` | YAML, Dockerfile, cấu hình triển khai | Phân loại theo khả năng hỗ trợ của công cụ |
| `vendor/` | Mã thư viện bên thứ ba | Thường loại khỏi phạm vi mã do nhóm sở hữu |

Đây là ví dụ phân loại, không phải quy tắc cứng cho mọi repository. Một thư mục `scripts/` có thể chứa script sản phẩm cần kiểm tra hoặc script tạm chỉ dùng trong phát triển. Cần xem nội dung và quyền sở hữu trước khi quyết định.

### 3.2. Kiểm tra khả năng hỗ trợ của analyzer

Với từng ngôn ngữ, cần xác minh:

1. Công cụ có parser và rule phù hợp với phiên bản ngôn ngữ đang dùng không?
2. Có cần compiler, SDK, runtime hoặc thông tin build để phân tích chính xác không?
3. Công cụ có hỗ trợ framework, cú pháp mới hoặc cấu trúc module của dự án không?
4. Có cần cấu hình đường dẫn source, test, binary hoặc báo cáo ngoài không?
5. Quality profile nào sẽ được áp dụng và ai quản lý profile đó?

Một số analyzer cần thông tin biên dịch hoặc file cấu hình build để hiểu dependency và kiểu dữ liệu. Nếu bỏ qua bước build hoặc không cung cấp thông tin cần thiết, phân tích có thể chỉ chạy ở chế độ hạn chế và bỏ sót một số loại vấn đề. Hãy đọc yêu cầu của analyzer đang dùng và kiểm tra log để biết nó đã nhận diện đúng ngôn ngữ, phiên bản và cấu trúc dự án hay chưa.

### 3.3. Dự án đa ngôn ngữ

Trong dự án đa ngôn ngữ, cần bảo đảm mỗi tệp được nhận diện đúng một cách nhất quán. Một file có phần mở rộng lạ hoặc được sinh từ template có thể bị nhận diện sai hoặc không được nhận diện. Các file cấu hình cũng có thể có analyzer riêng, nhưng không phải mọi loại tệp đều là mã nguồn cần tính vào cùng một chỉ số.

Nên lập danh sách ngôn ngữ và chủ sở hữu tương ứng. Khi thêm một ngôn ngữ mới vào repository, hãy cập nhật cấu hình phân tích, profile, bước build/test và báo cáo liên quan. Nếu chỉ thêm mã mà không cập nhật pipeline, phần mã mới có thể không được kiểm tra dù CI vẫn báo thành công.

## 4. Phân loại mã nguồn, mã kiểm thử và các tệp ngoài phạm vi

Sau khi xác định project và ngôn ngữ, cần phân loại đường dẫn. Đây là một trong những phần cấu hình quan trọng nhất vì nhiều công cụ áp dụng rule và chỉ số khác nhau cho mã nguồn sản phẩm, mã kiểm thử và các nhóm tệp khác.

### 4.1. Mã nguồn sản phẩm và mã kiểm thử

Mã nguồn sản phẩm (production source) thực hiện chức năng được phát hành hoặc triển khai. Mã kiểm thử (test source) kiểm tra hành vi của mã sản phẩm. Ví dụ, một dự án Java theo quy ước Maven có thể đặt mã sản phẩm trong `src/main/java/` và test trong `src/test/java/`; dự án khác có thể dùng cấu trúc riêng.

Phân loại đúng giúp công cụ:

- Áp dụng rule phù hợp với mã sản phẩm và mã test.
- Tính coverage trên đúng tập mã cần đo.
- Tránh tính các test helper như một phần của mã sản phẩm.
- Hiển thị issue trong ngữ cảnh mà nhóm có thể xử lý.

Không nên giả định mọi thư mục tên `test` đều chỉ chứa test hoặc mọi thư mục `src` đều là mã sản phẩm. Cần xác minh cấu trúc thực tế, quy ước build và cấu hình test runner.

### 4.2. Inclusion và exclusion

Inclusion xác định tệp hoặc đường dẫn được đưa vào phân tích. Exclusion xác định tệp hoặc đường dẫn bị bỏ khỏi một phần hoặc toàn bộ hoạt động phân tích. Tên thuộc tính và phạm vi tác động phụ thuộc công cụ; một số công cụ có các cấu hình riêng cho mã nguồn, test, coverage, duplication và phân tích bảo mật.

Ví dụ cấu hình khái niệm, không gắn với cú pháp của một sản phẩm cụ thể:

```yaml
analysis_scope:
  project_root: .
  production_sources:
    include:
      - services/customer-api/src/main/**
      - web/customer-portal/src/**
    exclude:
      - "**/generated/**"
      - "**/vendor/**"
  test_sources:
    include:
      - services/customer-api/src/test/**
      - web/customer-portal/tests/**
```

Khi chuyển ví dụ này sang công cụ thật, cần dùng đúng tên thuộc tính, cú pháp glob và quy tắc ưu tiên include/exclude do công cụ quy định. Đặc biệt, không được giả định một exclusion dùng cho coverage cũng tự động loại tệp khỏi phân tích issue hoặc duplication.

Ưu tiên khai báo đường dẫn cần phân tích một cách rõ ràng. Nếu dùng mẫu quá rộng như toàn bộ `**/*`, hãy kiểm tra xem nó có kéo theo tệp sinh tự động, dependency, fixture, tài liệu hoặc mã thử nghiệm không liên quan hay không.

### 4.3. Generated code, vendor và file cấu hình

Các loại tệp thường cần được xem xét riêng:

- **Generated code:** mã do compiler, schema generator, ORM hoặc công cụ khác sinh ra. Nếu nhóm không chỉnh sửa trực tiếp, việc tính mọi issue của loại mã này vào chất lượng mã viết tay có thể gây nhiễu. Tuy nhiên, vẫn cần đánh giá rủi ro của mã sinh ra khi nó là một phần sản phẩm và có thể ảnh hưởng bảo mật hoặc vận hành.
- **Vendor/third-party code:** mã thư viện bên ngoài được lưu kèm repository. Thông thường nhóm không chịu trách nhiệm sửa trực tiếp, nhưng cần quản lý phiên bản và lỗ hổng dependency bằng quy trình phù hợp.
- **Build output và cache:** thư mục như `build/`, `dist/`, `.gradle/`, `node_modules/` hoặc cache tương tự thường không phải nguồn cần phân tích lại như mã do nhóm viết.
- **Test fixture và dữ liệu mẫu:** có thể chứa mã hoặc dữ liệu giả lập. Cần quyết định chúng thuộc phạm vi kiểm tra nào và tránh làm lộ dữ liệu thật.
- **Tài liệu và cấu hình:** có thể cần kiểm tra bằng công cụ chuyên biệt, nhưng không nên mặc định tính vào cùng chỉ số với mã nguồn ứng dụng.

Không loại trừ chỉ vì một thư mục có nhiều cảnh báo. Mỗi exclusion nên có lý do, chủ sở hữu, phạm vi đường dẫn cụ thể và thời điểm xem xét lại nếu phù hợp. Với mã sinh tự động có ảnh hưởng đến sản phẩm, cần xác định kiểm tra ở giai đoạn sinh mã, kiểm tra schema nguồn hay kiểm tra artifact cuối cùng.

### 4.4. Tránh loại trừ quá rộng

Các mẫu như `src/**`, `**/service/**` hoặc `**/*.java` có thể vô tình loại bỏ phần lớn mã cần đánh giá. Sau khi thay đổi cấu hình, hãy xem thống kê số lượng tệp được phân tích theo ngôn ngữ và kiểm tra một số đường dẫn đại diện.

Nếu một lần phân tích đột ngột có số tệp bằng không, coverage biến mất hoặc số dòng mã giảm mạnh, hãy kiểm tra inclusion/exclusion trước khi kết luận chất lượng đã thay đổi. So sánh log và cấu hình với lần chạy gần nhất thành công sẽ giúp tìm ra nguyên nhân.

## 5. Chọn nhánh, commit và revision cần phân tích

Phạm vi không chỉ là tập thư mục; nó còn bao gồm phiên bản mã nguồn được kiểm tra. Một cấu hình đường dẫn đúng nhưng chạy trên nhánh sai vẫn tạo ra kết quả không đại diện cho thay đổi đang review.

### 5.1. Nhánh chính và nhánh phát triển

Nhánh chính (main branch) thường đại diện cho trạng thái tích hợp ổn định của dự án. Các nhánh tính năng chứa thay đổi đang phát triển. Tùy mục tiêu, nhóm có thể phân tích:

- Nhánh chính để theo dõi chất lượng tổng thể và làm mốc cho mã mới.
- Nhánh tính năng hoặc PR để đánh giá thay đổi trước khi merge.
- Nhánh bảo trì hoặc release để xác minh phiên bản đang được duy trì.
- Commit cụ thể để điều tra hoặc tái hiện một kết quả phân tích.

Tên nhánh có thể khác nhau giữa repository, ví dụ `main`, `master`, `develop` hoặc nhánh release. Không nên hard-code một tên nếu repository thực tế dùng tên khác. Cần cấu hình đúng nhánh chính trong hệ thống phân tích và bảo đảm CI gửi đúng branch/ref.

### 5.2. Phân tích PR

Phân tích PR tập trung vào thay đổi đang được đề xuất và liên kết kết quả với PR tương ứng. Tùy nền tảng, CI có thể checkout head commit của nhánh nguồn hoặc một merge revision tạm thời. Cấu hình phân tích phải gửi đúng thông tin repository, nhánh nguồn, nhánh đích và mã PR theo yêu cầu của công cụ.

Khi đọc kết quả, hãy kiểm tra commit SHA được phân tích có khớp với revision mới nhất của PR không. Nếu PR đã có commit mới nhưng báo cáo vẫn gắn với commit cũ, trạng thái check có thể không phản ánh thay đổi hiện tại.

### 5.3. Nhánh nền và định nghĩa mã mới

Mã mới (new code) thường được xác định bằng một trong các cách: so sánh với nhánh nền, so sánh với phiên bản trước, hoặc dùng một khoảng thời gian/điểm bắt đầu đã cấu hình. Cách xác định phụ thuộc công cụ và chính sách nhóm.

Nhánh nền phải là nhánh mà thay đổi sẽ được tích hợp vào hoặc là mốc được nhóm thống nhất. Nếu chọn nhầm nhánh, công cụ có thể đánh giá thiếu hoặc thừa phần mã mới. Với repository nhiều nhánh dài hạn, cần xác định rõ nền tương ứng cho từng loại nhánh release hoặc bảo trì.

Phân tích dựa trên Git cũng cần đủ thông tin lịch sử. Shallow clone có thể làm thiếu commit cha hoặc dữ liệu blame. Nếu công cụ yêu cầu lịch sử đầy đủ, CI cần fetch đủ commit và nhánh nền. Hãy làm theo yêu cầu cụ thể của công cụ thay vì luôn giả định checkout nông hoặc checkout toàn bộ đều phù hợp.

### 5.4. Không nhầm branch với revision

Branch là tên tham chiếu có thể di chuyển khi có commit mới; revision/commit là một trạng thái cụ thể trong lịch sử. Một pipeline cần ghi nhận commit SHA đã phân tích để có thể truy vết và tái hiện. Chỉ ghi tên nhánh là chưa đủ khi nhánh thay đổi liên tục.

Ví dụ, hai lần chạy cùng nhánh `feature/validate-input` có thể phân tích hai commit khác nhau. Khi so sánh kết quả, hãy đối chiếu commit SHA, thời điểm chạy, nhánh nền và phiên bản cấu hình phân tích.

## 6. Tổ chức phạm vi trong monorepo và multi-repo

Hai kiểu tổ chức phổ biến có các vấn đề về phạm vi khác nhau.

### 6.1. Monorepo

Monorepo lưu nhiều thành phần hoặc dịch vụ trong một repository. Lợi ích là dễ chia sẻ thư viện, thay đổi đồng bộ và quản lý phiên bản chung. Thách thức là phạm vi có thể rất lớn và một PR thường chỉ tác động đến một phần nhỏ.

Các cách tổ chức thường gặp:

1. **Một project phân tích cho toàn repository:** phù hợp khi công cụ hỗ trợ đa ngôn ngữ và nhóm cần một báo cáo tổng thể. Cần quản lý module, chủ sở hữu và đường dẫn rõ ràng.
2. **Nhiều project phân tích theo thành phần:** phù hợp khi dịch vụ có vòng đời, nhóm sở hữu hoặc quality gate riêng. Cần tránh tính trùng mã dùng chung và bảo đảm PR kích hoạt đúng các project bị ảnh hưởng.
3. **Project tổng hợp và project con:** có thể phù hợp khi công cụ hỗ trợ phân cấp project hoặc tổng hợp báo cáo. Cần xác định cách chỉ số được tổng hợp để tránh hiểu sai.

Nếu chỉ chạy phân tích cho các thư mục thay đổi, pipeline cần tính đến dependency giữa các mô-đun. Một thay đổi trong `shared-library` có thể ảnh hưởng nhiều dịch vụ dù các thư mục dịch vụ không đổi. Quy tắc phát hiện thành phần bị ảnh hưởng phải dựa trên dependency thực tế, không chỉ dựa trên danh sách tệp thay đổi.

### 6.2. Multi-repo

Trong mô hình multi-repo, mỗi dịch vụ hoặc thư viện có repository riêng. Phạm vi thường dễ giới hạn theo repository, nhưng dependency giữa các repository có thể khiến một thay đổi cần phối hợp nhiều pipeline. Nhóm cần thống nhất:

- Project phân tích nào tương ứng với repository nào?
- Phiên bản thư viện nội bộ nào được dùng khi build?
- Kết quả chất lượng được theo dõi riêng từng repository hay tổng hợp ở cấp sản phẩm?
- Khi thay đổi hợp đồng API hoặc schema dùng chung, những repository nào cần kiểm tra lại?

Không gộp các repository thành một phạm vi ảo nếu công cụ không thể truy vết revision, blame và quyền sở hữu một cách chính xác. Khi cần báo cáo cấp sản phẩm, có thể tổng hợp các kết quả project theo định danh và revision rõ ràng.

## 7. Ví dụ xác định phạm vi cho một dự án

Giả sử nhóm phát triển hệ thống đặt hàng với một repository gồm API Java, giao diện TypeScript và thư viện dùng chung:

```text
order-system/
├── api/
│   ├── src/main/java/
│   └── src/test/java/
├── storefront/
│   ├── src/
│   └── tests/
├── shared/
│   └── contracts/
├── generated/
├── vendor/
├── build/
└── .git/
```

Trước khi cấu hình công cụ, nhóm có thể lập bảng quyết định:

| Thành phần | Ngôn ngữ/loại | Đưa vào phạm vi? | Lý do và cách xử lý |
|---|---|---|---|
| `api/src/main/java/` | Java, mã sản phẩm | Có | Mã backend do nhóm sở hữu |
| `api/src/test/java/` | Java, mã test | Có, phân loại là test | Dùng để đánh giá test và nhận báo cáo coverage |
| `storefront/src/` | TypeScript, mã sản phẩm | Có | Mã giao diện do nhóm sở hữu |
| `storefront/tests/` | TypeScript, mã test | Có, phân loại là test | Chạy test và liên kết báo cáo tương ứng |
| `shared/contracts/` | Schema/định nghĩa hợp đồng | Tùy analyzer | Xác định công cụ kiểm tra schema hoặc analyzer phù hợp |
| `generated/` | Mã sinh tự động | Xem xét riêng | Xác định nguồn sinh và nơi kiểm tra phù hợp |
| `vendor/` | Mã bên thứ ba | Thường không tính như mã nhóm viết | Theo dõi dependency và lỗ hổng bằng quy trình tương ứng |
| `build/` | Artifact build | Không | Đầu ra tạm thời, không phải source đầu vào |

Tiếp theo, nhóm xác định revision: phân tích nhánh chính để tạo mốc, sau đó phân tích PR của `feature/discount-rule` so với nhánh đích mà PR sẽ merge vào. CI phải checkout đúng commit của PR, chạy build/test, xuất báo cáo và gửi thông tin branch/PR theo cấu hình của công cụ.

Khi có cảnh báo trong `api/src/main/java/`, nhóm backend là chủ sở hữu xử lý. Khi cảnh báo nằm trong `storefront/src/`, nhóm giao diện chịu trách nhiệm. Nếu cảnh báo liên quan `shared/contracts/`, cần xác định nhóm quản lý hợp đồng và các thành phần tiêu thụ bị ảnh hưởng. Cách gán trách nhiệm nên được thống nhất trước để issue không bị bỏ quên giữa các nhóm.

## 8. Ghi nhận và quản lý cấu hình phạm vi

Phạm vi phân tích là một phần của cấu hình kỹ thuật dự án. Nên quản lý cấu hình cùng repository hoặc trong hệ thống cấu hình có version control để thay đổi có thể review, truy vết và tái lập.

Một bản ghi phạm vi nên thể hiện ít nhất:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Repository/project key | Kết quả thuộc repository và project nào? |
| Project base directory | Thư mục gốc được dùng để phân giải đường dẫn là gì? |
| Production source | Những đường dẫn nào là mã nguồn sản phẩm? |
| Test source | Những đường dẫn nào là mã kiểm thử? |
| Language | Ngôn ngữ nào được phát hiện và analyzer nào xử lý? |
| Exclusions | Tệp nào bị loại, khỏi bước nào và vì sao? |
| Main branch | Nhánh chính nào làm mốc theo dõi? |
| PR/branch mapping | CI gửi thông tin nhánh, PR và commit như thế nào? |
| New code baseline | Mã mới được xác định so với mốc nào? |
| Ownership | Nhóm nào chịu trách nhiệm cho từng project/mô-đun? |

Khi thay đổi cấu trúc thư mục, thêm mô-đun, đổi ngôn ngữ, di chuyển repository hoặc đổi nhánh chính, cần xem lại phạm vi. Một cấu hình từng đúng có thể trở nên lỗi thời sau khi dự án thay đổi.

## 9. Lỗi phạm vi thường gặp và cách nhận biết

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Số lượng mã được phân tích bằng 0 hoặc giảm đột ngột | Sai project base directory, include/exclude quá rộng hoặc checkout thiếu source | Xem đường dẫn gốc, log file discovery và thống kê theo ngôn ngữ |
| Cảnh báo xuất hiện trong thư mục dependency | Vendor hoặc thư mục cài package chưa được loại đúng | Kiểm tra đường dẫn thực tế và quy tắc exclusion |
| Test bị tính như mã sản phẩm | Cấu hình test source chưa đúng | Đối chiếu cấu trúc test với cấu hình build và analyzer |
| Coverage không có dữ liệu | Test không chạy, báo cáo không được tạo/đọc hoặc source mapping sai | Kiểm tra log test, tệp báo cáo và đường dẫn cấu hình |
| Kết quả PR gắn với commit cũ | CI gửi sai revision hoặc trạng thái check chưa cập nhật | So sánh SHA trong CI với SHA mới nhất của PR |
| Mã mới bị tính sai | Nhánh nền sai hoặc lịch sử Git không đủ | Kiểm tra target branch, fetch depth và baseline |
| Một issue xuất hiện trong nhiều project | Tệp dùng chung bị đưa vào nhiều phạm vi | Rà soát project ownership và cách phân chia module |
| Ngôn ngữ mới không có issue | Analyzer chưa hỗ trợ hoặc file không được nhận diện | Xem log nhận diện ngôn ngữ và cấu hình analyzer |

Khi điều tra, nên thay đổi từng nhóm cấu hình và so sánh kết quả trước/sau. Nếu đồng thời đổi thư mục gốc, exclusions, nhánh nền và profile, sẽ khó xác định yếu tố nào làm thay đổi số liệu.

## 10. Quy trình thực hành xác định phạm vi

Có thể dùng trình tự sau trước khi bật quality gate cho một repository:

1. **Xác minh repository.** Kiểm tra đường dẫn gốc, remote, nhánh và commit mà CI sẽ checkout.
2. **Vẽ cấu trúc dự án.** Liệt kê project, mô-đun, dependency giữa các mô-đun và nhóm sở hữu.
3. **Kiểm kê ngôn ngữ.** Xác định phần mở rộng, framework, phiên bản và analyzer tương ứng.
4. **Phân loại đường dẫn.** Tách mã sản phẩm, test, generated code, vendor, build output, tài liệu và cấu hình.
5. **Thiết lập inclusion/exclusion.** Dùng đường dẫn cụ thể, ghi lý do cho từng loại trừ và kiểm tra quy tắc ưu tiên của công cụ.
6. **Chọn nhánh và baseline.** Xác định main branch, nhánh đích của PR và cách định nghĩa mã mới.
7. **Cấu hình CI.** Bảo đảm checkout đúng revision, fetch đủ lịch sử nếu cần, truyền thông tin branch/PR và tạo báo cáo test/coverage.
8. **Chạy thử và đối chiếu.** Kiểm tra số tệp, ngôn ngữ, đường dẫn, test report, coverage và issue mẫu.
9. **Review phạm vi với chủ sở hữu.** Xác nhận nhóm chịu trách nhiệm cho từng project/mô-đun và thống nhất ngoại lệ.
10. **Lưu cấu hình có version.** Đưa thay đổi vào quy trình review và định kỳ kiểm tra khi cấu trúc repository thay đổi.

## 11. Checklist trước lần phân tích đầu tiên

- [ ] Đã xác định đúng repository root và project base directory.
- [ ] Đã nhận diện dự án và các mô-đun nằm trong phạm vi.
- [ ] Đã lập danh sách ngôn ngữ và xác minh analyzer hỗ trợ phiên bản đang dùng.
- [ ] Đã phân biệt production source với test source.
- [ ] Đã xem xét generated code, vendor, build output, cache, fixture và tài liệu.
- [ ] Inclusion/exclusion dùng đường dẫn rõ ràng và có lý do.
- [ ] Không có exclusion rộng làm mất các thư mục source quan trọng.
- [ ] Đã xác định main branch, PR target branch và revision cần phân tích.
- [ ] Đã thống nhất cách xác định new code baseline.
- [ ] CI checkout đúng commit và có đủ lịch sử Git theo yêu cầu công cụ.
- [ ] Báo cáo test/coverage được tạo, chuyển giao và ánh xạ đúng source.
- [ ] Mã dùng chung không bị tính trùng ngoài dự kiến.
- [ ] Mỗi project/mô-đun có nhóm hoặc người sở hữu để xử lý cảnh báo.
- [ ] Cấu hình phạm vi được lưu, review và có thể tái lập.

## 12. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Repository root | Thư mục gốc của kho Git |
| Project base directory | Thư mục gốc mà công cụ dùng để phân giải đường dẫn phân tích |
| Project | Đơn vị phần mềm được quản lý và báo cáo chất lượng |
| Module | Thành phần trong một dự án hoặc repository |
| Monorepo | Một repository chứa nhiều dự án hoặc mô-đun |
| Multi-repo | Nhiều repository riêng cho các thành phần hoặc dịch vụ |
| Production source | Mã nguồn thực hiện chức năng sản phẩm |
| Test source | Mã kiểm thử xác minh hành vi sản phẩm |
| Inclusion | Quy tắc đưa tệp vào phạm vi |
| Exclusion | Quy tắc loại tệp khỏi một phần hoặc toàn bộ phân tích |
| Generated code | Mã được sinh tự động từ schema, template hoặc công cụ |
| Main branch | Nhánh chính được dùng làm mốc theo dõi dự án |
| Revision | Trạng thái mã cụ thể, thường được nhận diện bằng commit SHA |
| New code baseline | Mốc dùng để xác định phần mã mới |

Khi repository, project, module, ngôn ngữ, đường dẫn và revision được xác định rõ, kết quả phân tích mới phản ánh đúng phần mã nhóm chịu trách nhiệm. Phạm vi chính xác giúp rule và quality profile được áp dụng đúng, giúp coverage và duplication có ý nghĩa, đồng thời cho phép quality gate đánh giá thay đổi mới trên một mốc nhất quán. Hãy xem cấu hình phạm vi như một phần của quy trình phát triển: review khi có thay đổi cấu trúc, kiểm chứng bằng log và thống kê, rồi cập nhật cùng với repository và pipeline.
