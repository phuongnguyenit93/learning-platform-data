# Phân biệt tạo báo cáo cục bộ và gửi dữ liệu lên máy chủ

Trong quy trình kiểm tra chất lượng mã liên tục, phần lớn công việc chuẩn bị và phân tích ban đầu diễn ra trong môi trường của lập trình viên hoặc CI runner. Sau đó, kết quả có thể được lưu thành báo cáo cục bộ hoặc được gửi lên máy chủ để xử lý, lưu lịch sử và đánh giá quality gate. Hiểu ranh giới giữa hai cách này giúp nhóm biết dữ liệu nào được tạo ở đâu, dữ liệu nào rời khỏi môi trường build và nơi nào đưa ra kết luận chất lượng chính thức.

Với module **Continuous Inspection Fundamentals**, kiến trúc này là nền tảng để tích hợp rule, quality profile, quality gate và các chỉ số coverage, duplication, complexity vào commit, pull request (PR) và CI. Một báo cáo nằm trên máy runner có thể hữu ích để xem nhanh hoặc lưu làm artifact, nhưng chỉ kết quả được hệ thống trung tâm tiếp nhận và xử lý mới có thể cung cấp lịch sử tập trung, dashboard và trạng thái gate theo cấu hình của hệ thống đó.

## 1. Hai nơi xử lý và ba loại đầu ra cần phân biệt

**Tạo báo cáo cục bộ** nghĩa là công cụ chạy trong máy phát triển hoặc CI runner, tạo tệp kết quả tại workspace hoặc một thư mục đầu ra. Tệp đó có thể là HTML, JSON, XML, SARIF, báo cáo test, báo cáo coverage hoặc một gói kết quả riêng của analyzer. Tệp có thể được mở tại chỗ, đính kèm vào lần chạy CI hoặc lưu làm artifact.

**Gửi dữ liệu lên máy chủ** nghĩa là analyzer gửi gói kết quả phân tích và metadata đến dịch vụ trung tâm qua một giao thức được hỗ trợ, thường là HTTPS. Máy chủ tiếp nhận, xác thực, xử lý kết quả, lưu dữ liệu và cung cấp issue, measures, lịch sử, dashboard hoặc quality gate. Tùy sản phẩm, quá trình xử lý có thể diễn ra bất đồng bộ qua hàng đợi tác vụ.

Để tránh nhầm lẫn, cần tách ba loại đầu ra:

1. **Báo cáo kiểm thử và coverage:** được test runner hoặc công cụ coverage tạo ra sau khi chạy test. Chúng thường được tạo cục bộ và được analyzer đọc làm đầu vào.
2. **Báo cáo/gói phân tích của scanner:** được scanner tạo từ mã nguồn, cấu hình, thông tin build, dữ liệu SCM và các báo cáo liên quan. Đây là đầu ra có thể được lưu cục bộ hoặc gửi lên server, tùy chế độ của công cụ.
3. **Kết quả phân tích trên hệ thống trung tâm:** được máy chủ tạo sau khi tiếp nhận và xử lý gói phân tích. Kết quả này có thể gồm issue, measures, trạng thái quality gate và lịch sử theo project/branch/PR.

Một báo cáo coverage cục bộ không đồng nghĩa với báo cáo phân tích hoàn chỉnh. Tương tự, việc scanner tạo được gói phân tích không có nghĩa máy chủ đã xử lý xong hoặc quality gate đã đạt.

## 2. Kiến trúc tổng thể

Một hệ thống kiểm tra chất lượng thường có các thành phần sau:

- **Repository:** cung cấp mã nguồn, cấu hình build, lịch sử Git và thông tin branch/commit.
- **Build và test tools:** cài dependency, build dự án, chạy test và tạo báo cáo test/coverage.
- **Scanner/analyzer:** đọc mã và cấu hình, áp dụng rule hoặc thu thập dữ liệu phân tích, sau đó tạo kết quả cục bộ hoặc gói gửi đi.
- **CI runner hoặc máy phát triển:** môi trường thực thi các bước trên, giữ tệp tạm và log của lần chạy.
- **Máy chủ chất lượng mã:** quản lý project, rule, quality profile, policy, tiếp nhận kết quả, xử lý tác vụ và lưu lịch sử.
- **Giao diện và tích hợp:** hiển thị issue/measures, quality gate, dashboard và trạng thái trên PR hoặc CI.

```mermaid
flowchart LR
    subgraph Local[Máy phát triển hoặc CI runner]
        A[Checkout repository]
        B[Build và cài dependency]
        C[Chạy test và tạo coverage]
        D[Scanner phân tích mã]
        E[Báo cáo hoặc gói phân tích cục bộ]
        A --> B --> C --> D --> E
    end
    E -->|Lưu artifact / xem tại chỗ| F[Người phát triển hoặc CI artifacts]
    E -->|Gửi qua kết nối bảo mật| G[Máy chủ chất lượng mã]
    subgraph Server[Hệ thống trung tâm]
        G --> H[Tiếp nhận và xác thực]
        H --> I[Xử lý kết quả]
        I --> J[Lưu issue và measures]
        J --> K[Đánh giá quality gate]
        K --> L[Dashboard / API / PR status]
    end
    L --> M[CI và người review]
```

Sơ đồ thể hiện luồng khái niệm. Tên thành phần, định dạng báo cáo, cách scanner tải cấu hình và nơi thực hiện từng phép đo phụ thuộc sản phẩm. Một số công cụ tải rule/profile hoặc plugin từ server trước khi phân tích; một số công cụ thực hiện thêm xử lý ở server. Vì vậy, cần đọc tài liệu của analyzer đang dùng để xác định ranh giới thực tế.

## 3. Những gì diễn ra cục bộ

Môi trường cục bộ có thể là máy lập trình viên, container build hoặc runner do CI cấp. Các bước thường gồm checkout đúng revision, chuẩn bị môi trường, build, chạy test, tạo báo cáo và thực thi scanner.

### 3.1. Checkout và chuẩn bị đầu vào

Scanner cần biết repository, thư mục gốc, project key, nhánh, commit và các đường dẫn source/test. Tùy analyzer, nó cũng có thể cần file cấu hình build, binary đã biên dịch, dependency graph, thông tin SCM hoặc phiên bản runtime.

Ví dụ, một bước CI có thể kiểm tra revision trước khi phân tích:

```bash
git rev-parse --show-toplevel
git rev-parse HEAD
git status --short --branch
```

Kết quả giúp đối chiếu workspace với revision mà CI dự kiến kiểm tra. Nếu scanner chạy ở thư mục khác với thư mục build hoặc đường dẫn cấu hình không nhất quán, báo cáo coverage có thể không ghép được với source tương ứng.

### 3.2. Build, test và tạo báo cáo đầu vào

Build xác nhận dự án có thể được biên dịch hoặc đóng gói trong môi trường đã định. Test runner thực thi test và có thể tạo báo cáo kết quả. Công cụ coverage ghi nhận phần mã được thực thi, sau đó xuất dữ liệu ở định dạng mà analyzer hỗ trợ.

Ví dụ minh họa:

```bash
# Cài dependency theo lockfile và chạy kiểm thử
npm ci
npm test -- --coverage

# Kiểm tra các tệp báo cáo được tạo
ls coverage
```

Lệnh thực tế phụ thuộc framework và cấu hình dự án. Có dự án dùng JaCoCo, Cobertura, LCOV hoặc định dạng khác. Analyzer phải được cấu hình đúng đường dẫn và định dạng. Báo cáo coverage nên thuộc cùng revision với source đang được phân tích.

Các báo cáo test/coverage thường được tạo trước bước scanner. Scanner đọc chúng để nhập measures; chúng không nhất thiết là gói dữ liệu cuối cùng được gửi lên server. Nếu thiếu báo cáo hoặc sai đường dẫn, server có thể không nhận được coverage dù test đã chạy thành công.

### 3.3. Scanner phân tích tại máy runner

Scanner thường thực hiện một số công việc sau trong workspace:

1. Đọc tham số project, branch/PR và đường dẫn source/test.
2. Đọc cấu hình build, thông tin compiler hoặc binary nếu analyzer yêu cầu.
3. Nhận diện ngôn ngữ và tệp thuộc phạm vi.
4. Áp dụng các rule được cấu hình hoặc nhận từ máy chủ/cache.
5. Đọc báo cáo test, coverage và thông tin SCM nếu có.
6. Thu thập issue, measures và metadata.
7. Tạo báo cáo cục bộ hoặc gói phân tích để chuyển sang bước tiếp theo.

Không phải công cụ nào cũng thực hiện toàn bộ rule trong scanner. Có sản phẩm thực hiện phần lớn phân tích tại runner rồi gửi kết quả đã tổng hợp; sản phẩm khác có thể gửi dữ liệu cần thiết để server thực hiện thêm bước tính toán. Cần căn cứ vào kiến trúc của sản phẩm cụ thể.

### 3.4. Báo cáo cục bộ được lưu ở đâu?

Đường dẫn đầu ra thường do tham số scanner hoặc cấu hình pipeline quyết định. Báo cáo có thể nằm trong thư mục như `reports/`, `coverage/`, `build/reports/` hoặc thư mục tạm của công cụ. Không nên giả định một đường dẫn cố định nếu chưa kiểm tra cấu hình.

Một số định dạng thường gặp:

| Định dạng | Công dụng thường gặp |
|---|---|
| HTML | Đọc trực tiếp trong trình duyệt hoặc lưu làm artifact |
| JSON | Trao đổi dữ liệu có cấu trúc, tích hợp script hoặc công cụ khác |
| XML | Báo cáo test/coverage hoặc giao tiếp với công cụ build |
| LCOV | Dữ liệu coverage thường gặp trong hệ sinh thái JavaScript/TypeScript |
| SARIF | Trao đổi kết quả phân tích tĩnh và cảnh báo bảo mật giữa công cụ |
| Gói scanner riêng | Chứa dữ liệu nội bộ để scanner chuyển đến server |

Không phải mọi định dạng đều là báo cáo cuối cùng có thể đọc trực tiếp. Một gói scanner có thể chỉ dành cho server xử lý. Hãy xem hướng dẫn của công cụ trước khi mở, chỉnh sửa hoặc dùng gói đó như một báo cáo cho người dùng.

## 4. Báo cáo cục bộ: mục đích và giới hạn

Báo cáo cục bộ hữu ích khi lập trình viên cần phản hồi nhanh hoặc khi môi trường không có kết nối tới máy chủ chất lượng mã. Nó cũng hữu ích để lưu bằng chứng của một lần chạy CI và so sánh khi điều tra lỗi.

### 4.1. Trường hợp nên tạo báo cáo cục bộ

- Lập trình viên muốn kiểm tra nhanh một thay đổi trước khi commit.
- Nhóm cần xem kết quả test hoặc coverage trong môi trường phát triển.
- CI cần lưu báo cáo làm artifact để review hoặc tải về.
- Môi trường thử nghiệm chưa kết nối server trung tâm.
- Nhóm cần tái hiện lỗi scanner bằng cách giữ lại log và đầu ra cục bộ.

### 4.2. Lợi ích

- Có thể xem kết quả ngay tại máy runner sau khi công cụ kết thúc.
- Không nhất thiết cần gửi dữ liệu ra ngoài workspace nếu chỉ tạo và giữ báo cáo cục bộ.
- Dễ đính kèm artifact vào lần chạy CI để phục vụ review.
- Có thể hỗ trợ quy trình offline nếu analyzer và rule cần thiết đã được cài đặt/cấu hình sẵn.

### 4.3. Giới hạn

- Báo cáo chỉ tồn tại trong workspace hoặc nơi lưu artifact; nếu không lưu, dữ liệu có thể mất khi runner kết thúc.
- Kết quả không tự động xuất hiện trong dashboard trung tâm.
- Không có lịch sử tập trung theo project, branch hoặc PR trừ khi một hệ thống khác thu thập báo cáo.
- Máy phát triển có thể dùng phiên bản analyzer, rule hoặc cấu hình khác CI, khiến kết quả không nhất quán.
- Báo cáo cục bộ không tự động chứng minh quality gate của server đã được đánh giá.
- Một số scanner yêu cầu server để tải cấu hình, plugin hoặc policy nên không thể chạy đầy đủ khi offline.

Vì vậy, báo cáo cục bộ thường phù hợp cho phản hồi sớm và điều tra. Với quyết định merge, nhóm cần xác định rõ check nào là kết quả có thẩm quyền và hệ thống nào cung cấp trạng thái đó.

## 5. Gửi dữ liệu phân tích lên máy chủ

Khi cần kết quả tập trung, scanner gửi gói phân tích đến endpoint của hệ thống chất lượng mã. Quá trình này thường cần địa chỉ server, project key, thông tin branch/PR và thông tin xác thực. Tùy sản phẩm, server có thể cung cấp cấu hình hoặc rule cho scanner trước khi bắt đầu phân tích.

### 5.1. Dữ liệu có thể được gửi

Gói dữ liệu có thể chứa một số nhóm thông tin sau, tùy sản phẩm và cấu hình:

- **Định danh:** project key, repository, branch, PR, commit SHA và phiên bản scanner.
- **Thông tin source:** đường dẫn tệp, vị trí issue, cấu trúc hoặc metadata cần để hiển thị kết quả. Một số sản phẩm có thể gửi source text hoặc đoạn mã để hỗ trợ xem mã trên giao diện.
- **Issue:** rule được kích hoạt, vị trí, mức độ, loại vấn đề và thông tin cần thiết để người phát triển điều tra.
- **Measures:** coverage, duplication, complexity, số lượng issue và các chỉ số khác.
- **Thông tin kiểm thử:** dữ liệu hoặc tham chiếu đến báo cáo test/coverage đã được scanner đọc.
- **SCM metadata:** commit, tác giả, blame hoặc dữ liệu lịch sử nếu công cụ dùng chúng để xác định mã mới và gán issue.
- **Metadata phân tích:** thời gian chạy, phiên bản analyzer, cấu hình và trạng thái xử lý.

Không thể kết luận mọi scanner đều gửi toàn bộ các loại dữ liệu trên. Có công cụ gửi kết quả đã tổng hợp, có công cụ gửi thêm source hoặc dữ liệu cần để server xử lý. Hãy kiểm tra tài liệu, cấu hình và chính sách dữ liệu của sản phẩm đang triển khai trước khi đưa repository nhạy cảm vào phân tích tập trung.

### 5.2. Dữ liệu thường không cần gửi

Mật khẩu, token, private key, file `.env`, dữ liệu khách hàng thật và artifact triển khai không nên bị đưa vào gói phân tích chỉ vì chúng nằm trong workspace. Cấu hình phạm vi cần loại các tệp không liên quan; secrets phải được giữ trong kho secrets của CI và chỉ truyền cho bước cần dùng.

Việc loại trừ tệp khỏi phân tích không thay thế kiểm soát dữ liệu gửi lên server. Nhóm cần xem xét cả hai lớp: tệp nào scanner đọc/phân tích và nội dung nào scanner thực sự gửi qua mạng.

### 5.3. Kết nối và xác thực

Kết nối đến server thường dùng HTTPS để bảo vệ dữ liệu trên đường truyền. Scanner xác thực bằng token hoặc cơ chế được tổ chức hỗ trợ. Token cần:

- Được lưu trong secret manager hoặc secrets của CI.
- Chỉ cấp quyền tối thiểu cần cho project và thao tác phân tích.
- Không được ghi vào log, file cấu hình commit hoặc tham số dễ bị lưu lại ngoài ý muốn.
- Được luân chuyển và thu hồi khi không còn cần hoặc có dấu hiệu lộ.

Với runner tự quản lý, cần bảo đảm DNS, proxy, firewall, chứng thư TLS và quyền truy cập mạng phù hợp. Không tắt xác minh TLS để khắc phục tạm thời lỗi chứng thư; hãy cài CA hoặc cấu hình trust store theo chính sách của tổ chức.

### 5.4. Gói phân tích và mã định danh lần chạy

Sau khi scanner hoàn tất, một số nền tảng tạo mã tác vụ (task ID) hoặc mã phân tích để theo dõi quá trình xử lý. CI nên giữ mã này trong log hoặc metadata của lần chạy để có thể truy vết khi server báo lỗi.

Không nên tự sửa nội dung gói scanner nếu định dạng đó là giao thức nội bộ. Nếu cần lưu gói để điều tra, hãy dùng cơ chế artifact được công cụ hỗ trợ và áp dụng thời hạn lưu phù hợp với chính sách dữ liệu.

## 6. Máy chủ xử lý và tạo kết quả tập trung

Sau khi nhận gói, máy chủ có thể xác thực project, kiểm tra phiên bản, xếp tác vụ vào hàng đợi và thực hiện xử lý nền. Tùy kiến trúc, server có thể chuẩn hóa issue, tính hoặc tổng hợp measures, so sánh với dữ liệu trước đó, cập nhật trạng thái branch/PR và đánh giá quality gate.

Một luồng xử lý khái niệm:

```mermaid
sequenceDiagram
    participant CI as CI runner / Scanner
    participant API as Server API
    participant Queue as Hàng đợi xử lý
    participant Engine as Analysis processor
    participant Store as Kho dữ liệu
    participant Gate as Quality gate
    CI->>API: Gửi gói phân tích + project/revision metadata
    API->>API: Xác thực và kiểm tra yêu cầu
    API-->>CI: Trả mã tác vụ hoặc xác nhận tiếp nhận
    API->>Queue: Đưa tác vụ vào hàng đợi
    Queue->>Engine: Chuyển tác vụ xử lý
    Engine->>Store: Lưu issue và measures
    Engine->>Gate: Đánh giá điều kiện chất lượng
    Gate->>Store: Lưu trạng thái gate
    CI->>API: Kiểm tra trạng thái tác vụ/gate
    API-->>CI: Trả kết quả xử lý và quality gate
```

Phản hồi tiếp nhận từ API chỉ xác nhận server đã nhận yêu cầu. Nó không nhất thiết có nghĩa phân tích đã hoàn tất. CI cần chờ trạng thái xử lý cuối cùng hoặc dùng cơ chế callback/webhook được nền tảng hỗ trợ.

### 6.1. Xử lý đồng bộ và bất đồng bộ

Trong xử lý đồng bộ, yêu cầu chỉ trả kết quả sau khi server hoàn tất công việc. Trong xử lý bất đồng bộ, server nhận gói, trả task ID rồi xử lý nền; client kiểm tra trạng thái sau đó. Phân tích repository lớn thường có thể mất thời gian nên nhiều nền tảng dùng hàng đợi hoặc tác vụ nền.

CI cần phân biệt các trạng thái như:

- **Submitted/accepted:** server đã tiếp nhận yêu cầu.
- **Pending/queued:** tác vụ đang chờ xử lý.
- **Processing:** server đang phân tích hoặc cập nhật kết quả.
- **Success/completed:** tác vụ đã xử lý xong.
- **Failed/error:** tác vụ không thể hoàn tất; cần đọc lỗi chi tiết.
- **Quality gate passed/failed:** kết luận chính sách chất lượng sau khi có kết quả phân tích.

Tên trạng thái thực tế phụ thuộc sản phẩm. Một tác vụ có thể xử lý thành công nhưng quality gate vẫn fail. Đây là hai kết quả khác nhau: trạng thái xử lý cho biết server có phân tích được hay không; trạng thái gate cho biết measures có đáp ứng chính sách hay không.

### 6.2. Quality profile và rule

Máy chủ thường quản lý rule và quality profile tập trung, hoặc phân phối cấu hình cần thiết cho scanner. Profile xác định nhóm rule được áp dụng cho ngôn ngữ/phạm vi tương ứng. Nhờ quản lý tập trung, các lần phân tích có thể dùng cùng một bộ quy tắc đã được phê duyệt.

Tuy nhiên, cần theo dõi phiên bản analyzer, profile và cấu hình theo thời gian. Nếu profile thay đổi, kết quả của hai lần phân tích có thể khác dù source không đổi. Khi so sánh, nên ghi nhận thời điểm phân tích và phiên bản/cấu hình liên quan.

### 6.3. Lưu lịch sử và hiển thị

Sau khi xử lý, server có thể lưu kết quả theo project, branch, PR và commit. Người dùng có thể xem:

- Danh sách issue và vị trí trong mã.
- Measures như coverage, duplication và complexity.
- Xu hướng chất lượng qua nhiều lần phân tích.
- Kết quả theo nhánh hoặc phần mã mới.
- Trạng thái quality gate và điều kiện chưa đạt.
- Thông tin liên kết PR/commit để review và truy vết.

Lịch sử tập trung giúp nhóm quan sát thay đổi theo thời gian và phát hiện chất lượng suy giảm. Để dữ liệu so sánh có ý nghĩa, các lần chạy cần dùng project key, branch mapping, baseline và phạm vi phân tích nhất quán.

## 7. CI nhận kết quả server như thế nào?

Để tích hợp quality gate vào PR, CI cần theo dõi tiến trình sau khi gửi gói phân tích. Một pipeline khái niệm có thể gồm:

```yaml
steps:
  - checkout_revision
  - install_dependencies
  - build_project
  - run_tests_and_export_coverage
  - run_scanner_and_submit_analysis
  - wait_for_server_processing
  - read_quality_gate_status
  - publish_ci_status_to_pull_request
```

Đây là pseudocode mô tả thứ tự, không phải cấu hình chạy trực tiếp trên một nền tảng CI cụ thể. Cần dùng task polling, webhook hoặc integration chính thức của sản phẩm.

Các điểm cần xác minh:

1. Scanner gửi đúng project, branch/PR và commit SHA.
2. Server trả mã tác vụ hoặc cơ chế nhận biết lần phân tích.
3. CI chờ đúng tác vụ của revision hiện tại, không đọc nhầm kết quả cũ.
4. CI phân biệt lỗi phân tích với quality gate fail.
5. PR nhận được trạng thái check phù hợp với chính sách bảo vệ nhánh.

Nếu CI chỉ chạy scanner rồi kết thúc ngay sau khi server xác nhận tiếp nhận, pipeline có thể xanh trước khi quality gate được tính. Để dùng gate làm điều kiện merge, phải chờ kết quả cuối cùng và ánh xạ trạng thái đúng.

## 8. So sánh báo cáo cục bộ và gửi dữ liệu lên server

| Tiêu chí | Báo cáo cục bộ | Gửi dữ liệu lên server |
|---|---|---|
| Nơi tạo/tiếp nhận | Workspace máy phát triển hoặc CI runner | Scanner gửi lên dịch vụ trung tâm; server xử lý và lưu |
| Mục tiêu | Phản hồi nhanh, điều tra, lưu artifact | Quản lý chất lượng tập trung và quyết định theo chính sách |
| Kết nối mạng | Có thể không cần, nếu công cụ hỗ trợ offline | Cần kết nối và xác thực đến server |
| Lịch sử | Phụ thuộc việc lưu artifact và nơi lưu | Thường được quản lý theo project/branch/PR |
| Dashboard | Không tự có dashboard tập trung | Có thể hiển thị trên giao diện server |
| Quality gate | Không mặc nhiên là kết quả gate chính thức của server | Server đánh giá gate theo cấu hình trung tâm |
| Chia sẻ kết quả | Tệp hoặc artifact cần được chia sẻ riêng | Người có quyền có thể xem trên hệ thống trung tâm |
| Rủi ro vận hành | Mất artifact, lệch cấu hình giữa máy | Lỗi mạng, quyền, server, hàng đợi hoặc xử lý nền |
| Quản trị dữ liệu | Dữ liệu ở workspace và kho artifact | Dữ liệu được truyền và lưu theo chính sách server |

Hai cách có thể bổ sung cho nhau. Nhóm có thể tạo báo cáo cục bộ để kiểm tra nhanh, sau đó gửi kết quả phân tích chính thức lên server khi PR được cập nhật. Điều quan trọng là ghi rõ báo cáo nào dùng để tham khảo và trạng thái nào được dùng để quyết định merge.

## 9. Ví dụ một lần phân tích từ máy lập trình viên đến PR

Giả sử một lập trình viên sửa logic tính giảm giá trong repository. Luồng điển hình:

1. Lập trình viên tạo nhánh và sửa mã, sau đó chạy build/test cục bộ.
2. Test runner tạo báo cáo test và coverage trong workspace.
3. Scanner đọc source, cấu hình, báo cáo coverage và thông tin Git.
4. Nếu chạy chế độ local report, scanner tạo đầu ra để lập trình viên xem hoặc CI lưu artifact. Kết quả chưa tự xuất hiện trên dashboard trung tâm.
5. Khi push commit và mở/cập nhật PR, CI chạy scanner với project key, PR metadata, target branch và commit SHA.
6. Scanner tạo gói phân tích và gửi đến server qua kết nối đã xác thực.
7. Server tiếp nhận, xử lý issue/measures, lưu kết quả và đánh giá quality gate.
8. CI chờ kết quả của đúng task, sau đó cập nhật trạng thái check trên PR.
9. Người review mở dashboard hoặc PR decoration để xem issue mới, coverage, duplication, complexity và điều kiện gate chưa đạt.
10. Nếu cần sửa, lập trình viên tạo commit mới; CI chạy lại và gửi kết quả gắn với revision mới.

Trong ví dụ này, báo cáo coverage được tạo cục bộ, scanner dùng nó làm đầu vào, gói phân tích được gửi lên server, còn quality gate được đánh giá sau khi server xử lý. Mỗi đầu ra có một vai trò và thời điểm khác nhau.

## 10. Bảo mật và quản trị dữ liệu

Gửi kết quả phân tích lên server có nghĩa là dữ liệu rời khỏi workspace của runner. Trước khi triển khai, nhóm cần hiểu dữ liệu nào được truyền, ai có quyền xem, dữ liệu được lưu bao lâu và server đặt ở đâu.

### 10.1. Kiểm kê dữ liệu trước khi bật upload

Hãy xác minh:

- Scanner gửi issue/measures hay cả source text, snippet hoặc dữ liệu SCM?
- Có gửi đường dẫn nội bộ, tên người commit, email hoặc metadata repository không?
- Báo cáo test/coverage có chứa tên test, đường dẫn hoặc dữ liệu nhạy cảm không?
- Có file cấu hình hoặc generated code nào chứa thông tin bí mật không?
- Server là dịch vụ nội bộ hay bên ngoài tổ chức; vùng lưu trữ và thời hạn lưu là gì?
- Quyền xem project, issue, source và artifact được cấp cho nhóm nào?

Không đưa dữ liệu khách hàng thật vào test report nếu không cần thiết. Dùng dữ liệu giả lập hoặc đã được khử nhận dạng. Kiểm tra artifact và log vì chúng cũng có thể chứa đường dẫn, biến môi trường hoặc thông tin không nên chia sẻ.

### 10.2. Bảo vệ token và thông tin xác thực

Token phân tích chỉ nên có quyền cần thiết cho project. Lưu token trong secrets, giới hạn người có quyền sửa pipeline, tránh in giá trị ra log và không commit vào repository. Nếu có nhiều môi trường, nên dùng token riêng cho từng môi trường để dễ thu hồi và kiểm soát.

### 10.3. Kiểm soát quyền truy cập và lưu trữ

Máy chủ nên áp dụng quyền truy cập theo project/nhóm. Nhóm cần biết ai được xem source, issue, measures, log và báo cáo. Thời hạn lưu cần phù hợp chính sách nội bộ và yêu cầu tuân thủ. Artifact cục bộ cũng cần thời hạn lưu và quyền tải xuống phù hợp, đặc biệt khi CI lưu báo cáo từ nhánh không đáng tin cậy.

## 11. Lỗi thường gặp và cách điều tra

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Scanner chạy xong nhưng dashboard không có lần phân tích mới | Chỉ tạo báo cáo cục bộ hoặc chưa gửi gói lên server | Kiểm tra chế độ scanner, log upload và project key |
| API báo đã nhận nhưng CI chưa có quality gate | Server đang xử lý bất đồng bộ | Kiểm tra task ID và trạng thái xử lý cuối cùng |
| Upload thất bại | Sai URL, DNS/proxy/firewall, TLS hoặc server không khả dụng | Kiểm tra endpoint, kết nối và log lỗi mạng; giữ xác minh TLS bật |
| Server từ chối yêu cầu | Token sai/hết hạn, thiếu quyền, project key không hợp lệ | Kiểm tra secret, quyền project và định danh gửi lên |
| Kết quả xuất hiện ở project hoặc branch khác | Sai project key hoặc branch/PR metadata | Đối chiếu tham số scanner với repository và PR |
| Coverage không có trên dashboard | Test không tạo báo cáo, sai định dạng/đường dẫn hoặc source mapping sai | Kiểm tra file coverage và log import của scanner |
| CI xanh dù quality gate chưa đạt | Pipeline không chờ hoặc không đọc trạng thái gate | Kiểm tra bước wait/poll và cách ánh xạ exit status |
| CI báo gate cũ | Đọc nhầm task hoặc không gắn kết quả với commit hiện tại | Đối chiếu task ID, commit SHA và PR revision |
| Kết quả local khác server | Khác phiên bản scanner, profile, rule, branch hoặc cấu hình | So sánh phiên bản và metadata của hai lần chạy |

Khi điều tra, hãy xác định lỗi xảy ra ở giai đoạn nào: tạo báo cáo đầu vào, scanner phân tích, tạo gói, upload, server tiếp nhận, server xử lý hay trả kết quả về CI. Đọc log của đúng giai đoạn và lưu task ID/commit SHA để truy vết. Không nên chạy lặp lại nhiều lần bằng token khác nhau trước khi xác định nguyên nhân, vì có thể tạo nhiều tác vụ trùng lặp.

## 12. Checklist triển khai

Trước khi đưa tích hợp server vào pipeline commit/PR, nhóm nên xác nhận:

- [ ] Đã phân biệt test/coverage report, scanner analysis report và kết quả server.
- [ ] Đã xác định scanner thực hiện những bước nào tại runner và bước nào ở server.
- [ ] Đường dẫn source, test, binary và coverage report được cấu hình chính xác.
- [ ] Báo cáo cục bộ được lưu làm artifact nếu cần điều tra hoặc review.
- [ ] Đã xác minh chính xác dữ liệu scanner gửi lên server theo tài liệu sản phẩm.
- [ ] Server URL, project key, branch/PR và commit SHA được truyền đúng.
- [ ] Kết nối dùng TLS hợp lệ và token được lấy từ secrets.
- [ ] Token có quyền tối thiểu và không xuất hiện trong log hoặc artifact.
- [ ] Chính sách dữ liệu, quyền xem và thời hạn lưu được xác nhận.
- [ ] CI theo dõi task đến khi server xử lý xong.
- [ ] CI phân biệt task processing success với quality gate pass/fail.
- [ ] PR nhận trạng thái từ đúng lần phân tích và đúng revision.
- [ ] Có cách xử lý lỗi mạng/server và lưu thông tin truy vết.
- [ ] Có bước kiểm tra lại khi scanner, profile, rule hoặc cấu hình thay đổi.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Local report | Báo cáo được tạo và lưu trong workspace hoặc môi trường cục bộ |
| Test report | Báo cáo kết quả chạy kiểm thử |
| Coverage report | Dữ liệu về phần mã được thực thi trong quá trình test |
| Scanner/analyzer | Công cụ thu thập và phân tích mã nguồn, tạo kết quả phân tích |
| Analysis bundle/report | Gói kết quả và metadata được scanner tạo để lưu hoặc gửi đi |
| Upload/submission | Gửi gói phân tích đến máy chủ |
| Server processing | Quá trình máy chủ xử lý và lưu kết quả phân tích |
| Task ID | Mã định danh tác vụ xử lý trên server |
| Quality profile | Tập rule áp dụng cho ngôn ngữ hoặc phạm vi mã |
| Quality gate | Điều kiện đánh giá kết quả chất lượng |
| CI status check | Trạng thái kiểm tra được trả về cho commit hoặc PR |
| Artifact | Tệp đầu ra được lưu từ một bước hoặc lần chạy CI |

Tạo báo cáo cục bộ giúp lập trình viên và CI có đầu ra để xem, lưu hoặc điều tra. Gửi dữ liệu lên máy chủ đưa kết quả vào quy trình quản lý tập trung, nơi hệ thống có thể lưu lịch sử, hiển thị issue/measures và đánh giá quality gate. Khi hiểu rõ từng loại báo cáo, gói phân tích, dữ liệu được truyền và trạng thái xử lý, nhóm có thể thiết kế pipeline minh bạch, bảo vệ dữ liệu và bảo đảm quyết định trên PR dựa trên kết quả của đúng revision.
