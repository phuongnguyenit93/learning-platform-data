# Vai trò của bộ phân tích, scanner, bộ thu báo cáo và nền tảng tổng hợp

Đánh giá chất lượng mã liên tục trong commit, pull request (PR) và CI cần nhiều thành phần phối hợp. Mã nguồn phải được phân tích theo các quy tắc đã chọn; kết quả kiểm thử và coverage cần được thu thập; các báo cáo phải gắn với đúng dự án, nhánh và commit; cuối cùng nhóm phát triển cần một nơi để xem phát hiện, theo dõi xu hướng và quyết định thay đổi có đạt điều kiện chất lượng hay không.

Trong một kiến trúc phổ biến, bốn thành phần đảm nhiệm các công việc chính:

- **Bộ phân tích (analyzer):** hiểu mã nguồn hoặc sản phẩm đã biên dịch, áp dụng quy tắc và tạo phát hiện cùng chỉ số phân tích.
- **Scanner:** kết nối quy trình build/CI với hoạt động phân tích; chuẩn bị ngữ cảnh dự án, điều phối công cụ, thu thập dữ liệu và gửi kết quả.
- **Bộ thu báo cáo (report collector):** tiếp nhận, kiểm tra, chuẩn hóa và kết hợp các báo cáo từ nhiều công cụ hoặc giai đoạn kiểm tra.
- **Nền tảng tổng hợp:** lưu trữ và trình bày kết quả tập trung, quản lý vòng đời phát hiện, tính quality gate và hỗ trợ theo dõi chất lượng theo thời gian.

Ranh giới giữa các thành phần có thể khác nhau theo sản phẩm. Một công cụ có thể gộp scanner với analyzer, hoặc để nền tảng đảm nhiệm luôn việc tiếp nhận báo cáo. Vì vậy, cần hiểu chức năng và luồng dữ liệu thay vì chỉ dựa vào tên gọi của một sản phẩm cụ thể.

## 1. Kiến trúc tổng thể

Một luồng kiểm tra chất lượng thường bắt đầu từ kho mã và pipeline CI. Scanner khởi tạo công việc phân tích, analyzer kiểm tra mã, các công cụ kiểm thử xuất báo cáo, bộ thu báo cáo tập hợp dữ liệu và nền tảng tổng hợp xử lý kết quả. Sau đó trạng thái chất lượng có thể được trả về cho CI hoặc PR.

```mermaid
flowchart LR
    A[Kho mã và PR] --> B[Pipeline CI]
    B --> C[Scanner]
    C --> D[Bộ phân tích]
    D --> E[Báo cáo phân tích]
    B --> F[Kiểm thử tự động]
    F --> G[Báo cáo test và coverage]
    E --> H[Bộ thu báo cáo]
    G --> H
    C --> H
    H --> I[Nền tảng tổng hợp]
    I --> J[Dashboard và danh sách phát hiện]
    I --> K[Quality gate]
    K --> L[Trạng thái CI / PR]
```

Sơ đồ thể hiện các trách nhiệm logic. Trong triển khai thực tế, bộ thu báo cáo có thể là một dịch vụ phía máy chủ, một bước trong scanner hoặc một giao diện tiếp nhận của nền tảng. Báo cáo coverage thường do công cụ kiểm thử tạo ra; scanner có thể tìm và chuyển báo cáo đó nhưng không nhất thiết tự đo coverage.

## 2. Bộ phân tích: hiểu mã và áp dụng quy tắc

**Bộ phân tích (analyzer)** là thành phần thực hiện việc kiểm tra nội dung mã hoặc cấu trúc chương trình. Tùy ngôn ngữ và loại phân tích, analyzer có thể đọc trực tiếp mã nguồn, xây dựng cây cú pháp trừu tượng (AST), kiểm tra kiểu, phân tích luồng điều khiển/luồng dữ liệu hoặc đọc bytecode và sản phẩm đã biên dịch.

Analyzer thường thực hiện các bước:

1. Nhận đầu vào cần phân tích, ví dụ tệp nguồn, cấu hình build, bytecode hoặc metadata dự án.
2. Phân tích cú pháp và cấu trúc để hiểu các thành phần của chương trình.
3. Nạp tập quy tắc tương ứng với ngôn ngữ, phiên bản và phạm vi dự án.
4. Chạy các phép kiểm tra và tính toán chỉ số mà công cụ hỗ trợ.
5. Tạo phát hiện có vị trí, mã quy tắc, mức độ, thông điệp và đôi khi có gợi ý sửa.

Các loại kết quả có thể gồm lỗi tiềm ẩn, code smell, vấn đề bảo mật theo mẫu, đoạn mã trùng lặp và độ phức tạp. Analyzer cũng có thể phát hiện một số vấn đề về kiểu hoặc cách sử dụng API. Khả năng thực tế phụ thuộc vào ngôn ngữ, framework, phiên bản analyzer và cấu hình.

### Quy tắc và quality profile

Một **rule (quy tắc)** mô tả điều kiện cần kiểm tra và loại vấn đề mà công cụ sẽ báo. Ví dụ, một quy tắc có thể phát hiện việc sử dụng tài nguyên mà không đóng đúng cách hoặc một mẫu truy vấn có nguy cơ tạo lỗ hổng.

**Quality profile (hồ sơ chất lượng)** là tập quy tắc được chọn để áp dụng cho một ngôn ngữ hoặc phạm vi mã. Profile quyết định analyzer sẽ kiểm tra những gì và có thể bao gồm tham số, mức độ hoặc cấu hình riêng của từng quy tắc. Cùng một mã nguồn có thể tạo ra kết quả khác nhau nếu profile hoặc phiên bản analyzer khác nhau.

Nhóm cần quản lý thay đổi profile có kiểm soát. Bật quá nhiều quy tắc ít giá trị có thể tạo nhiễu; tắt quy tắc quan trọng có thể làm giảm khả năng phát hiện. Khi thay đổi profile, nên thử trên phạm vi đại diện, xem tác động tới cảnh báo và CI, sau đó thông báo cho các nhóm sử dụng.

### Analyzer chạy ở đâu?

Có hai mô hình thường gặp:

- **Phân tích tại máy chạy CI:** analyzer chạy trong môi trường build hoặc thông qua thư viện được scanner gọi. Kết quả ban đầu được tạo gần với mã nguồn và sau đó gửi lên máy chủ.
- **Phân tích phía máy chủ:** scanner gửi mã, metadata hoặc dữ liệu phân tích trung gian; nền tảng thực hiện một phần hoặc toàn bộ việc phân tích ở phía máy chủ.

Nhiều hệ thống kết hợp hai cách. Cần xác định rõ phần nào chạy ở đâu để cấu hình tài nguyên, quyền truy cập, phiên bản công cụ và xử lý sự cố phù hợp.

Analyzer chỉ có thể đánh giá những thuộc tính mà quy tắc và ngữ cảnh của nó mô tả được. Một cảnh báo không tự động chứng minh lỗi nghiệp vụ, và việc không có cảnh báo cũng không chứng minh chương trình đúng. Kết quả cần được xem cùng kiểm thử và đánh giá của con người.

## 3. Scanner: kết nối CI với công cụ phân tích

**Scanner** là chương trình hoặc tác vụ điều phối quá trình phân tích trong một dự án. Nó thường được chạy như một bước trong pipeline CI hoặc từ máy phát triển. Scanner giúp nền tảng phân tích nhận biết đang kiểm tra dự án nào, phiên bản mã nào và thay đổi thuộc nhánh hay PR nào.

Các nhiệm vụ phổ biến của scanner gồm:

- Đọc cấu hình dự án, chẳng hạn mã định danh dự án, thư mục nguồn, thư mục loại trừ và phiên bản ngôn ngữ.
- Xác định ngữ cảnh Git/SCM: commit, nhánh, PR, tác giả hoặc thông tin thay đổi nếu hệ thống hỗ trợ.
- Kết nối với quy trình build để lấy classpath, bytecode hoặc metadata cần cho phân tích ngôn ngữ.
- Tải hoặc gọi analyzer phù hợp, truyền cấu hình và điều phối bước phân tích.
- Tìm các báo cáo có sẵn như test result, coverage hoặc báo cáo từ công cụ bảo mật bên ngoài.
- Đóng gói kết quả và gửi lên nền tảng tổng hợp bằng kết nối được xác thực.
- Trả mã thoát hoặc trạng thái để pipeline biết bước phân tích đã chạy thành công hay thất bại.

Scanner thường không quyết định toàn bộ ý nghĩa của cảnh báo. Nó là cầu nối điều phối và vận chuyển dữ liệu. Một số scanner có tích hợp sẵn analyzer hoặc tự thực hiện vài phép kiểm tra, nhưng cần xem tài liệu của công cụ để biết ranh giới chính xác.

### Cấu hình scanner

Một cấu hình scanner thường cần xác định:

| Nhóm cấu hình | Mục đích |
|---|---|
| Định danh dự án | Gắn kết quả với đúng dự án trên nền tảng |
| Phạm vi nguồn | Xác định thư mục/tệp cần phân tích và loại trừ hợp lệ |
| Ngôn ngữ và build | Cung cấp phiên bản runtime, công cụ build và thông tin biên dịch cần thiết |
| SCM và PR | Gắn kết quả với commit, nhánh hoặc pull request |
| Báo cáo kiểm thử | Chỉ đường dẫn tới test result và coverage report đã tạo |
| Kết nối nền tảng | Địa chỉ máy chủ, chứng thực và cấu hình truyền dữ liệu |

Không nên đưa token hoặc mật khẩu vào file cấu hình được commit lên kho mã. Thông tin xác thực cần lấy từ secret store hoặc biến môi trường được CI quản lý, giới hạn quyền và luân chuyển theo chính sách bảo mật.

Ví dụ dưới đây là cấu hình minh họa theo ý tưởng, tên thuộc tính cụ thể phụ thuộc scanner:

```yaml
quality_scan:
  project_key: orders-service
  source_paths:
    - src/main
  test_paths:
    - src/test
  coverage_report: build/reports/coverage.xml
  scm_revision: "$CI_COMMIT_SHA"
  pull_request: "$CI_PULL_REQUEST_ID"
  server_url: "$QUALITY_PLATFORM_URL"
  token_from: "$QUALITY_PLATFORM_TOKEN"
```

Điều quan trọng là đường dẫn báo cáo phải trỏ tới tệp thực sự được tạo trong job trước đó, và mã commit phải trùng với revision mà pipeline đang kiểm tra.

## 4. Bộ thu báo cáo: tiếp nhận và chuẩn hóa kết quả

Trong một quy trình có nhiều công cụ, kết quả có thể nằm ở nhiều định dạng và xuất hiện ở các thời điểm khác nhau. Analyzer tạo báo cáo phát hiện; framework kiểm thử tạo test result; thư viện coverage tạo báo cáo độ bao phủ; công cụ bảo mật hoặc kiểm tra dependency có thể tạo báo cáo riêng. **Bộ thu báo cáo (report collector)** chịu trách nhiệm đưa các nguồn dữ liệu này vào một luồng tiếp nhận có thể xử lý thống nhất.

Các trách nhiệm điển hình gồm:

1. **Tiếp nhận:** đọc tệp cục bộ, nhận dữ liệu từ scanner hoặc nhận báo cáo qua API.
2. **Kiểm tra hợp lệ:** xác nhận định dạng, phiên bản schema, mã dự án, revision và các trường bắt buộc.
3. **Chuẩn hóa:** ánh xạ tên trường, mức độ nghiêm trọng, loại phát hiện và đường dẫn tệp về mô hình dữ liệu chung.
4. **Kết hợp:** liên kết phát hiện với commit/PR, ghép báo cáo coverage với tệp nguồn và nhận diện dữ liệu trùng nếu có cơ chế định danh phù hợp.
5. **Chuyển giao:** gửi dữ liệu đã kiểm tra tới dịch vụ xử lý hoặc kho lưu trữ của nền tảng tổng hợp.
6. **Phản hồi lỗi:** báo rõ báo cáo nào thiếu, sai định dạng, không khớp revision hoặc không thể nhập.

Không phải hệ thống nào cũng có một dịch vụ độc lập tên là report collector. Vai trò này có thể được thực hiện bởi scanner, một plugin CI, một API tiếp nhận hoặc một thành phần ingestion trong nền tảng. Khi thiết kế tích hợp, hãy xác định rõ nơi thực hiện từng bước để tránh bỏ sót hoặc xử lý lặp.

### Vì sao cần chuẩn hóa?

Mỗi công cụ có thể dùng thuật ngữ, mã lỗi, định dạng và cách biểu diễn vị trí khác nhau. Ví dụ, một báo cáo có thể gọi mức nghiêm trọng là `critical`, báo cáo khác dùng `blocker`. Bộ thu cần ánh xạ theo chính sách đã thống nhất để nền tảng so sánh và hiển thị nhất quán.

Một bản ghi phát hiện đã chuẩn hóa thường cần một số thông tin như:

| Trường dữ liệu | Ý nghĩa |
|---|---|
| Project ID | Dự án sở hữu phát hiện |
| Revision/commit | Phiên bản mã được kiểm tra |
| Branch hoặc PR | Ngữ cảnh thay đổi |
| File path và vị trí | Tệp, dòng hoặc vùng mã liên quan |
| Rule ID | Quy tắc đã tạo phát hiện |
| Category và severity | Nhóm vấn đề và mức độ |
| Message | Giải thích ngắn về vấn đề |
| Tool/version | Công cụ và phiên bản tạo kết quả |
| Fingerprint | Định danh ổn định hỗ trợ nhận diện cùng phát hiện qua nhiều lần chạy, nếu được hỗ trợ |

Đường dẫn tệp cần được chuẩn hóa theo thư mục gốc của dự án. Nếu scanner chạy trong container với một đường dẫn nhưng nền tảng nhận một đường dẫn khác, vị trí phát hiện có thể không mở đúng tệp trong PR. Tương tự, báo cáo coverage thuộc commit cũ không nên được ghép với mã của commit mới.

### Xử lý báo cáo thiếu hoặc không hợp lệ

Một tệp báo cáo không tồn tại không đồng nghĩa coverage bằng 0 hoặc không có phát hiện. Nó có thể cho thấy job kiểm thử chưa chạy, đường dẫn cấu hình sai, artifact chưa được truyền giữa các job hoặc collector không đọc được định dạng. Hệ thống nên phân biệt rõ:

- Báo cáo hợp lệ và có dữ liệu.
- Báo cáo hợp lệ nhưng không có kết quả.
- Báo cáo không được tạo hoặc không được cung cấp.
- Báo cáo có nhưng không thể phân tích hoặc không khớp revision.

Phân biệt các trạng thái này giúp nhóm tránh kết luận sai về chất lượng mã và tìm đúng bước gây lỗi trong pipeline.

## 5. Nền tảng tổng hợp: nơi quản lý chất lượng tập trung

**Nền tảng tổng hợp** là hệ thống trung tâm nhận kết quả đã phân tích hoặc đã chuẩn hóa, lưu trữ chúng theo dự án và phiên bản mã, rồi cung cấp khả năng truy vấn, theo dõi và ra quyết định.

Các chức năng thường gặp gồm:

- Lưu trữ phát hiện, chỉ số và lịch sử theo dự án, nhánh, PR và commit.
- Hiển thị danh sách lỗi, code smell, vấn đề bảo mật, duplication, complexity và coverage.
- Quản lý vòng đời phát hiện: phát hiện mới, còn tồn tại, đã sửa, được xác nhận không áp dụng hoặc được chấp nhận theo ngoại lệ.
- So sánh chất lượng giữa các lần phân tích và theo dõi chất lượng mã mới.
- Quản lý quality profile và các cấu hình phân tích theo quyền hạn.
- Đánh giá **quality gate** và cung cấp trạng thái cho CI/PR.
- Tạo dashboard, báo cáo và xu hướng giúp nhóm ưu tiên cải tiến.
- Cung cấp API hoặc webhook để tích hợp với kho mã, hệ thống quản lý công việc và các công cụ phát triển.

### Phân biệt quality profile và quality gate

Hai cấu hình này thường cùng nằm trong nền tảng nhưng phục vụ hai mục đích khác nhau:

- **Quality profile** quyết định analyzer áp dụng quy tắc nào khi kiểm tra mã.
- **Quality gate** quyết định kết quả phân tích cần đáp ứng những điều kiện nào để được xem là đạt.

Ví dụ, profile bật quy tắc phát hiện lỗi tiềm ẩn và code smell. Gate có thể yêu cầu không có lỗi nghiêm trọng mới, coverage trên mã mới đạt ngưỡng của dự án và duplication không vượt giới hạn đã thống nhất. Gate đánh giá dữ liệu đã được xử lý; nó không thay thế analyzer và cũng không tự tạo ra báo cáo kiểm thử.

### Theo dõi mã mới và đường cơ sở

Để tránh việc nợ kỹ thuật cũ làm mọi PR mới bị chặn, nhiều nhóm theo dõi riêng **new code (mã mới)**. Nền tảng cần một đường cơ sở (baseline) hoặc quy tắc xác định phần thay đổi, chẳng hạn so sánh với nhánh đích, ngày bắt đầu hoặc một mốc phiên bản.

Nếu baseline thay đổi không nhất quán, cùng một PR có thể hiển thị phạm vi mã mới khác nhau giữa các lần chạy. Vì vậy, cần thống nhất cách xác định nhánh đích, revision và thời điểm phân tích. Các chỉ số coverage, duplication và complexity nên được diễn giải cùng phạm vi mã mà chúng đo lường.

Nền tảng có thể hiển thị quality gate ở trạng thái đạt, không đạt hoặc chưa đủ dữ liệu. Trạng thái chưa đủ dữ liệu cần được giải thích rõ, ví dụ thiếu coverage report hoặc phân tích chưa hoàn tất; không nên âm thầm xem dữ liệu thiếu là đạt.

## 6. Luồng dữ liệu trong một pull request

Một luồng tham khảo từ lúc lập trình viên đẩy commit tới khi PR nhận trạng thái chất lượng gồm:

1. **Tạo revision:** lập trình viên đẩy commit lên nhánh PR. CI lấy đúng revision và thông tin nhánh đích.
2. **Build và test:** pipeline cài dependency, biên dịch nếu cần, chạy unit/integration test và tạo báo cáo kết quả cùng coverage.
3. **Khởi chạy scanner:** scanner đọc cấu hình, nhận diện dự án/PR/commit, thu thập metadata build và gọi analyzer.
4. **Phân tích:** analyzer áp dụng quality profile, kiểm tra mã và tạo phát hiện cùng các chỉ số được hỗ trợ.
5. **Thu báo cáo:** collector hoặc thành phần tương đương đọc báo cáo phân tích, test, coverage và các báo cáo tích hợp; xác thực định dạng và revision.
6. **Tổng hợp:** nền tảng liên kết kết quả với dự án, PR và baseline, cập nhật danh sách phát hiện và chỉ số.
7. **Đánh giá gate:** nền tảng tính các điều kiện quality gate và gửi trạng thái về CI hoặc hệ thống quản lý PR.
8. **Phản hồi:** nhóm xem phát hiện, sửa mã hoặc kiểm thử nếu cần, rồi pipeline chạy lại trên revision mới.

```mermaid
sequenceDiagram
    participant Dev as Lập trình viên
    participant CI as Pipeline CI
    participant Scan as Scanner
    participant Ana as Analyzer
    participant Collect as Bộ thu báo cáo
    participant Platform as Nền tảng tổng hợp
    Dev->>CI: Push commit / cập nhật PR
    CI->>CI: Build và chạy test
    CI->>Scan: Khởi chạy phân tích với revision
    Scan->>Ana: Gửi mã và cấu hình phân tích
    Ana-->>Scan: Phát hiện và chỉ số
    CI->>Collect: Test result và coverage report
    Scan->>Collect: Báo cáo phân tích và metadata
    Collect->>Platform: Dữ liệu đã kiểm tra/chuẩn hóa
    Platform->>Platform: Cập nhật phát hiện và tính quality gate
    Platform-->>CI: Trạng thái gate
    CI-->>Dev: Kết quả PR và liên kết báo cáo
```

Các bước có thể chạy song song. Chẳng hạn, unit test và phân tích tĩnh có thể chạy ở hai job riêng để giảm thời gian chờ. Khi đó pipeline cần lưu artifact và đảm bảo bộ thu chỉ tổng hợp sau khi các job bắt buộc hoàn tất hoặc đánh dấu rõ dữ liệu nào chưa sẵn sàng.

## 7. Ví dụ tổ chức pipeline CI

Một pipeline khái quát có thể chia thành các job sau:

```yaml
stages:
  - build
  - test
  - analyze
  - publish

build:
  stage: build
  script:
    - ./build-command
  artifacts:
    paths:
      - build/classes/

test:
  stage: test
  script:
    - ./test-command
    - ./coverage-command
  artifacts:
    paths:
      - build/test-results/
      - build/reports/coverage.xml

analyze:
  stage: analyze
  script:
    - ./quality-scanner
  needs:
    - build
    - test

publish:
  stage: publish
  script:
    - ./collect-and-publish-reports
  needs:
    - analyze
    - test
```

Đây là cấu trúc minh họa, không phải cú pháp dùng chung cho mọi nền tảng CI. Lệnh build, test, scanner và publish phải được thay bằng công cụ thực tế của dự án. Nếu scanner tự thu và gửi tất cả báo cáo, có thể không cần job publish riêng. Nếu nền tảng nhận báo cáo trực tiếp từ scanner, cần tránh gửi lại cùng một artifact khiến kết quả bị nhân đôi.

Các nguyên tắc tổ chức pipeline:

- Dùng cùng một revision cho build, test, scanner và báo cáo được tổng hợp.
- Truyền artifact qua cơ chế của CI với thời hạn lưu hợp lý; không dựa vào file tạm chỉ tồn tại trong một job khác.
- Chỉ rõ báo cáo nào là bắt buộc và báo cáo nào tùy chọn.
- Không đánh dấu gate đạt khi phân tích chưa hoàn tất hoặc dữ liệu bắt buộc chưa được nhập.
- Giữ token trong secret store và giới hạn quyền của tài khoản CI.
- Đặt timeout, retry và xử lý lỗi truyền mạng phù hợp để sự cố tạm thời không tạo báo cáo sai lệch.

## 8. Mô hình triển khai và ranh giới tin cậy

Các thành phần có thể triển khai theo một số cách:

| Mô hình | Đặc điểm | Điểm cần cân nhắc |
|---|---|---|
| Scanner và analyzer cùng chạy trong CI | Phân tích gần mã nguồn; kết quả được gửi lên nền tảng | Cần quản lý phiên bản công cụ, cache, tài nguyên runner và token |
| Scanner trong CI, analyzer xử lý phía máy chủ | CI gửi dữ liệu hoặc metadata; máy chủ thực hiện phần phân tích | Cần bảo đảm kết nối, năng lực xử lý máy chủ và chính sách dữ liệu mã nguồn |
| Nhiều scanner gửi về một nền tảng chung | Nhiều ngôn ngữ hoặc kho mã dùng chung nơi tổng hợp | Cần chuẩn hóa định danh dự án, quy tắc và mức độ giữa các nguồn |
| Collector trung gian riêng | Tập trung xác thực, chuyển đổi và hợp nhất báo cáo trước khi vào nền tảng | Thêm một thành phần vận hành; cần theo dõi hàng đợi, retry và lỗi nhập dữ liệu |

Khi mã nguồn hoặc báo cáo đi qua các thành phần, cần xác định ranh giới tin cậy:

- Chỉ cho phép scanner kết nối tới endpoint đã được phê duyệt; xác thực bằng token có phạm vi tối thiểu.
- Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm vào log và artifact công khai.
- Kiểm soát quyền đọc mã nguồn và báo cáo theo dự án, nhóm và môi trường.
- Xem xét nội dung báo cáo trước khi hiển thị rộng; báo cáo có thể chứa đường dẫn nội bộ, tên người dùng hoặc đoạn mã nhạy cảm.
- Giới hạn quyền của job phân tích, đặc biệt khi chạy trên mã từ fork hoặc nguồn chưa tin cậy.
- Theo dõi phiên bản analyzer, scanner, schema báo cáo và quality profile để có thể giải thích khác biệt giữa các lần chạy.

Một PR từ fork không nên được cấp secret có quyền ghi lên nền tảng nếu chính sách bảo mật chưa cho phép. Có thể chạy phân tích trong chế độ quyền hạn hạn chế, dùng token chỉ đọc hoặc chuyển bước publish sang pipeline tin cậy sau khi kiểm tra nguồn thay đổi.

## 9. Theo dõi vận hành và xử lý sự cố

Khi kết quả không xuất hiện hoặc quality gate có trạng thái bất thường, cần xác định thành phần nào trong luồng dữ liệu gặp vấn đề. Một số tình huống thường gặp:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có phân tích trên nền tảng | Scanner chưa chạy, sai project key hoặc upload thất bại | Xem log scanner, endpoint, mã thoát và định danh dự án |
| Thiếu coverage | Job test không chạy, artifact không được truyền hoặc sai đường dẫn | Kiểm tra log test, file coverage và cấu hình đường dẫn trong scanner/collector |
| Báo cáo bị từ chối | Schema không hỗ trợ, tệp hỏng hoặc revision không khớp | Xem lỗi ingestion, phiên bản định dạng và commit trong metadata |
| Vị trí phát hiện sai | Đường dẫn giữa runner và nền tảng không được ánh xạ đúng | Kiểm tra base directory, source root và quy tắc chuẩn hóa path |
| Kết quả trùng lặp | Cùng báo cáo được gửi nhiều lần hoặc thiếu fingerprint ổn định | Kiểm tra job publish, định danh phát hiện và cơ chế deduplication |
| Quality gate chưa có kết quả | Phân tích đang xử lý, dữ liệu bắt buộc còn thiếu hoặc lỗi tính gate | Xem trạng thái xử lý, báo cáo đầu vào và log nền tảng |
| Kết quả thay đổi bất thường | Profile, phiên bản công cụ, baseline hoặc phạm vi nguồn thay đổi | So sánh cấu hình và metadata giữa các lần chạy |

Nên có log hoặc mã tương quan (correlation ID) xuyên suốt scanner, collector và nền tảng để truy vết một lần phân tích. Log cần cho biết project, revision, thời điểm, phiên bản công cụ, trạng thái gửi/nhận và lỗi có thể hành động; không chứa bí mật hoặc toàn bộ nội dung mã nguồn.

### Phân biệt lỗi phân tích với lỗi nhập báo cáo

Nếu analyzer không chạy, thường sẽ thiếu báo cáo phân tích hoặc scanner báo lỗi trước khi upload. Nếu analyzer chạy thành công nhưng collector từ chối báo cáo, log có thể cho thấy lỗi schema, kích thước, quyền hoặc revision. Nếu dữ liệu đã được nhập nhưng gate không đạt, cần xem điều kiện gate và phát hiện cụ thể. Tách ba tình huống này giúp nhóm xử lý đúng nơi và không sửa mã chỉ vì lỗi hạ tầng báo cáo.

## 10. Checklist thiết kế tích hợp

- [ ] Đã xác định thành phần nào thực hiện phân tích và analyzer chạy ở CI hay phía máy chủ.
- [ ] Scanner nhận đúng project, branch/PR và commit đang được build.
- [ ] Quality profile và phiên bản analyzer được quản lý có kiểm soát.
- [ ] Báo cáo test, coverage và phân tích có định dạng được hỗ trợ.
- [ ] Collector xác thực, chuẩn hóa và gắn dữ liệu với đúng revision.
- [ ] Nền tảng tổng hợp lưu được lịch sử, phát hiện, chỉ số và trạng thái quality gate.
- [ ] Pipeline xử lý rõ trường hợp thiếu báo cáo, phân tích thất bại và gate chưa có kết quả.
- [ ] Token, quyền truy cập và dữ liệu báo cáo tuân theo chính sách bảo mật.
- [ ] Có log và mã tương quan để truy vết một lần phân tích xuyên suốt các thành phần.
- [ ] Nhóm có cách theo dõi chất lượng mã mới và xem lại thay đổi về profile, baseline hoặc phiên bản công cụ.

## Kết luận

Bộ phân tích hiểu mã và áp dụng quy tắc; scanner điều phối công việc, gắn ngữ cảnh dự án và kết nối CI với các công cụ; bộ thu báo cáo tiếp nhận, kiểm tra, chuẩn hóa và kết hợp dữ liệu; nền tảng tổng hợp lưu trữ, hiển thị kết quả và đánh giá quality gate. Khi ranh giới trách nhiệm và luồng dữ liệu giữa bốn thành phần được xác định rõ, nhóm có thể theo dõi chất lượng mã mới qua commit và PR, xử lý cảnh báo dựa trên bằng chứng và truy tìm nguyên nhân khi pipeline hoặc báo cáo gặp sự cố.
