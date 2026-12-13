# Kết hợp kiểm thử đơn vị, tích hợp và nhiều mô-đun

Coverage có ý nghĩa hơn khi phản ánh nhiều cách phần mềm được sử dụng. Unit test kiểm tra các đơn vị nhỏ trong phạm vi cô lập; integration test kiểm tra sự phối hợp giữa các thành phần; các mô-đun trong cùng dự án có thể có source và test riêng nhưng vẫn phụ thuộc lẫn nhau. Nếu chỉ lấy báo cáo từ một loại test hoặc một mô-đun, nhóm có thể bỏ sót những đường thực thi quan trọng.

Để kết hợp coverage đúng cách, cần hiểu mỗi bộ test chạy mã nào, báo cáo được tạo từ revision nào, các báo cáo có cùng định nghĩa coverage hay không và cách công cụ hợp nhất dữ liệu. Không thể cộng trực tiếp các phần trăm coverage của unit test, integration test hoặc các mô-đun. Cần hợp nhất dữ liệu thực thi theo phần tử mã duy nhất, sau đó tính lại tỷ lệ trên phạm vi đã xác định.

Trong module **Continuous Inspection Fundamentals**, cách tổ chức này giúp CI cung cấp bằng chứng coverage nhất quán cho scanner, theo dõi mã mới và quality gate, đồng thời tránh số liệu bị thiếu hoặc bị tính trùng khi dự án có nhiều cấp độ kiểm thử và nhiều mô-đun.

## 1. Vai trò của từng cấp độ kiểm thử đối với coverage

Các cấp độ kiểm thử có thể thực thi cùng một phần mã nhưng với mục tiêu và môi trường khác nhau.

| Loại kiểm thử | Phạm vi chính | Coverage thường giúp quan sát |
|---|---|---|
| Unit test | Hàm, lớp hoặc đơn vị nhỏ trong môi trường cô lập | Logic nội bộ, điều kiện, nhánh và trường hợp biên của đơn vị |
| Integration test | Tương tác giữa các lớp, module, service hoặc hệ thống phụ thuộc | Đường đi qua ranh giới thành phần, adapter, repository, API và xử lý giao tiếp |
| End-to-end test | Luồng nghiệp vụ xuyên suốt qua nhiều thành phần | Những đường thực thi được kích hoạt bởi kịch bản gần với cách sử dụng thực tế |

Unit test thường chạy nhanh và giúp xác định vùng logic chưa được kiểm tra. Integration test có thể thực thi các đường mã chỉ xuất hiện khi kết nối cơ sở dữ liệu, message broker, API hoặc module khác. E2E test cung cấp thêm bằng chứng cho các luồng xuyên suốt, nhưng thường chậm và phụ thuộc môi trường hơn.

Coverage không cho biết test thuộc cấp độ nào nếu báo cáo không giữ metadata hoặc được tổ chức tách biệt. Vì vậy, nên đặt tên và lưu báo cáo theo loại test để có thể xem riêng từng nguồn, đồng thời tạo báo cáo tổng hợp khi cần.

## 2. Unit test và integration test bổ sung cho nhau

Một unit test có thể mock dependency để kiểm tra logic của một lớp mà không gọi hệ thống thật. Cách này cô lập hành vi và thường giúp đo coverage của logic nội bộ. Tuy nhiên, mock có thể khiến một số đường tích hợp không được thực thi.

Integration test sử dụng các thành phần thật hoặc môi trường gần thực tế hơn, ví dụ database chạy trong container, HTTP server thử nghiệm hoặc message broker. Nó có thể thực thi code ở nhiều module cùng lúc. Nhờ vậy, integration coverage có thể bổ sung những dòng hoặc nhánh mà unit test chưa đi qua.

Ví dụ, `OrderService` gọi `InventoryClient` và `OrderRepository`:

```text
Unit test:
  OrderServiceTest
    -> mock InventoryClient
    -> mock OrderRepository
    -> kiểm tra logic tính và xác nhận đơn hàng

Integration test:
  OrderFlowIT
    -> OrderService thật
    -> InventoryClient adapter thật
    -> database thử nghiệm
    -> kiểm tra giao dịch và kết quả lưu dữ liệu
```

Unit test có thể kiểm tra nhánh khi tồn kho đủ/không đủ thông qua mock. Integration test kiểm tra thêm việc chuyển đổi request, truy vấn repository, transaction và ánh xạ phản hồi. Hai loại test có thể cùng thực thi một số dòng trong `OrderService`, nhưng cũng có thể mở rộng coverage sang các thành phần khác nhau.

### 2.1. Khi nào nên xem riêng từng báo cáo?

Nên xem coverage riêng theo loại test khi cần:

- Xác định unit test có bao phủ logic cốt lõi hay không.
- Phát hiện integration test chưa chạy được adapter hoặc luồng giao tiếp.
- Điều tra một nhánh chỉ được thực thi bởi một môi trường cụ thể.
- Theo dõi thời gian chạy và độ ổn định của từng test suite.
- Tránh việc integration test làm tổng coverage tăng nhưng unit test của logic quan trọng vẫn yếu.

Tổng coverage trả lời câu hỏi về hợp của các đường thực thi được quan sát trong những suite đã chọn. Nó không thay thế việc đánh giá riêng chất lượng từng suite.

### 2.2. Không xem integration coverage là bằng chứng thay thế assertion

Integration test có thể đi qua nhiều dòng mã nhưng vẫn kiểm tra chưa đủ kết quả. Ví dụ, test gửi request và nhận HTTP 200 nhưng không xác minh dữ liệu được ghi đúng, transaction được commit đúng hoặc trạng thái tồn kho không bị cập nhật sai.

Hãy đọc coverage cùng test report và assertion. Coverage cho biết đường mã đã chạy; assertion cho biết test đã xác minh điều gì.

## 3. Hợp nhất coverage từ nhiều bộ test

Khi unit test và integration test tạo các báo cáo riêng, nhóm có thể cần một báo cáo tổng hợp. Cách đúng thường là hợp nhất dữ liệu coverage ở mức dòng, statement, branch hoặc phần tử mà công cụ hỗ trợ, rồi tính lại tỷ lệ.

### 3.1. Coverage tổng hợp là hợp của các phần tử đã được thực thi

Giả sử một phạm vi có 100 dòng mã có thể thực thi:

- Unit test thực thi 60 dòng.
- Integration test thực thi 50 dòng.
- Có 30 dòng được cả hai bộ test thực thi.

Tổng số dòng được thực thi bởi ít nhất một bộ test là:

\[
|U \cup I| = |U| + |I| - |U \cap I|
\]

\[
= 60 + 50 - 30 = 80
\]

Do đó coverage tổng hợp là:

\[
\frac{80}{100} \times 100\% = 80\%
\]

Không được cộng 60% và 50% thành 110%. Cũng không nên lấy trung bình 55% nếu mục tiêu là tính số dòng duy nhất đã được thực thi. Tỷ lệ tổng hợp cần phản ánh hợp của các phần tử đã cover.

### 3.2. Dùng dữ liệu thô hoặc cơ chế merge do công cụ hỗ trợ

Một số công cụ tạo execution data riêng cho mỗi test suite rồi cung cấp lệnh merge. Công cụ khác cho phép nhập nhiều report vào một lần phân tích. Có hệ thống chỉ hỗ trợ một report tổng hợp ở định dạng nhất định.

Nên ưu tiên cơ chế merge chính thức của công cụ coverage. Không tự nối file XML/LCOV hoặc cộng bộ đếm nếu chưa hiểu schema và quy tắc merge. Một báo cáo có thể chứa số đếm theo dòng, branch, session hoặc source path; thao tác nối văn bản có thể làm trùng file hoặc sai bộ đếm.

### 3.3. Giữ báo cáo riêng bên cạnh báo cáo tổng hợp

Khi hợp nhất, vẫn nên lưu báo cáo unit và integration riêng nếu nhóm cần điều tra. Báo cáo tổng hợp phục vụ một số đo toàn bộ phạm vi; báo cáo riêng cho biết loại test nào thực thi phần mã nào.

## 4. Tránh cộng trùng dữ liệu coverage

Một lỗi phổ biến là coi mỗi report như một phần coverage độc lập. Thực tế, nhiều report có thể cùng mô tả một source file và cùng một dòng mã.

### 4.1. Cùng dòng mã xuất hiện trong nhiều report

Nếu unit test và integration test cùng thực thi dòng `validateOrder`, dòng đó chỉ được tính là một dòng covered trong tổng coverage của source. Dữ liệu có thể lưu số lần thực thi, nhưng coverage nhị phân thường chỉ cần biết phần tử có được thực thi ít nhất một lần hay không.

Với branch coverage, cần hợp nhất trạng thái từng nhánh. Một nhánh có thể được unit test thực thi, nhánh còn lại do integration test thực thi. Sau merge, cả hai nhánh có thể được đánh dấu covered nếu dữ liệu và mapping khớp.

### 4.2. Cùng source được report dưới nhiều đường dẫn

Một job có thể ghi đường dẫn tuyệt đối như `D:/agent/work/project/src/OrderService.java`, trong khi job khác ghi đường dẫn tương đối `src/OrderService.java`. Nếu hệ thống không chuẩn hóa source path, cùng một file có thể bị xem là hai file riêng, làm sai số tử số hoặc mẫu số.

Nên chạy các job với quy ước project root nhất quán hoặc dùng source mapping do công cụ hỗ trợ. Kiểm tra tên file, module, package và đường dẫn sau khi merge.

### 4.3. Không trộn báo cáo thuộc các revision khác nhau

Report của commit cũ không được hợp nhất với report của commit mới chỉ vì cùng tên file. Source có thể đã thay đổi số dòng, cấu trúc branch hoặc vị trí lệnh. Mọi report trong một bộ tổng hợp cần gắn với cùng revision và cấu hình tương thích.

## 5. Coverage trong dự án nhiều mô-đun

Một repository có thể chứa nhiều module, mỗi module có source, test, dependency và báo cáo riêng. Ví dụ:

```text
commerce-platform/
├── shared-kernel/
│   ├── src/main/
│   └── src/test/
├── catalog-service/
│   ├── src/main/
│   └── src/test/
├── order-service/
│   ├── src/main/
│   └── src/test/
└── integration-tests/
    └── src/test/
```

Unit test của `order-service` có thể tập trung vào source module đó. Integration test ở `integration-tests` có thể gọi `order-service`, `catalog-service` và `shared-kernel`. Khi chạy test, coverage agent có thể thu thập dữ liệu của nhiều module, nhưng cần biết source nào thuộc project/module nào để tổng hợp đúng.

### 5.1. Báo cáo theo module và báo cáo toàn dự án

Nhóm thường cần hai góc nhìn:

- **Module coverage:** tỷ lệ của từng module, giúp chủ sở hữu biết thành phần nào thiếu test.
- **Aggregate/project coverage:** tỷ lệ trên toàn bộ source scope của dự án, giúp quality gate và dashboard có số liệu tổng thể.

Không nên chỉ xem aggregate coverage. Một module quan trọng có thể có coverage rất thấp nhưng bị module lớn có coverage cao che khuất trong số tổng hợp.

### 5.2. Tính coverage toàn dự án theo trọng số

Khi các module có tập source không chồng lặp và dùng cùng định nghĩa coverage, tỷ lệ toàn dự án nên được tính từ tổng phần tử đã cover chia cho tổng phần tử có thể cover:

\[
C_{project} = \frac{\sum_i Covered_i}{\sum_i Total_i} \times 100\%
\]

Ví dụ:

| Module | Covered LOC | Total executable LOC | Coverage |
|---|---:|---:|---:|
| `shared-kernel` | 900 | 1.000 | 90% |
| `catalog-service` | 180 | 300 | 60% |
| `order-service` | 700 | 1.000 | 70% |
| **Toàn dự án** | **1.780** | **2.300** | **77,4%** |

Coverage toàn dự án là `1.780 / 2.300 = 77,4%`. Không lấy trung bình cộng đơn giản của 90%, 60% và 70% (73,3%) vì các module có kích thước khác nhau.

Trong thực tế, công cụ có thể dùng line, statement hoặc branch elements thay cho LOC. Điều quan trọng là cộng số tử số và mẫu số của cùng loại phần tử, cùng phạm vi và cùng cách đo.

### 5.3. Xử lý module dùng chung hoặc source bị tính trùng

Nếu cùng một thư viện source được đưa vào nhiều project hoặc module, tổng hợp bằng cách cộng tất cả báo cáo có thể đếm source đó nhiều lần. Cần xác định quyền sở hữu và phạm vi tính:

- Source dùng chung được tính một lần trong project tổng hợp.
- Các project độc lập có thể có báo cáo riêng nếu mỗi project chịu trách nhiệm một lần phân tích riêng.
- Nếu một module được build nhiều lần với cấu hình khác nhau, cần quyết định đó là nhiều biến thể cần đo riêng hay một source scope chung.

Không nên gộp các tỷ lệ từ project có phạm vi overlap mà không loại trùng source. Nếu công cụ hỗ trợ project hierarchy hoặc aggregate report, hãy dùng cơ chế chính thức và xác minh cách nó xử lý module dùng chung.

## 6. Integration test có thể tạo coverage cho nhiều module

Một integration test chạy ở module kiểm thử riêng nhưng thực thi code thuộc các module sản phẩm. Nếu chỉ thu thập coverage trong thư mục của test module, báo cáo có thể không chứa code của các service được gọi.

Để thu thập đúng, cần cấu hình instrumentation/agent cho các process chứa code cần đo. Với ứng dụng nhiều process hoặc container, có thể cần bật agent ở từng service, thu thập execution data từ từng môi trường rồi hợp nhất theo hướng dẫn công cụ.

### 6.1. Mô hình một process

Nếu integration test và ứng dụng chạy trong cùng JVM/process hoặc cùng runtime được instrument, một agent có thể ghi nhận execution data của nhiều module đã nạp. Cần xác nhận agent bao phủ các class/source mong muốn và không chỉ đo test harness.

### 6.2. Mô hình nhiều process hoặc container

Trong hệ thống service tách biệt, test runner có thể gọi API của một hoặc nhiều container. Coverage của code trong service chỉ được thu thập nếu service process được khởi chạy với cơ chế instrumentation tương ứng và có cách xuất execution data.

Một luồng có thể là:

1. Build image hoặc artifact có hỗ trợ coverage instrumentation theo môi trường test.
2. Khởi chạy từng service với agent hoặc cấu hình coverage.
3. Chạy integration/E2E test từ test runner.
4. Thu thập execution data từ từng service sau khi test hoàn tất.
5. Lưu metadata service, module, commit và build ID.
6. Hợp nhất dữ liệu theo module/source mapping và tạo report.
7. Gửi report cho scanner hoặc lưu artifact.

Không phải mọi runtime đều hỗ trợ cùng một cách. Việc thu thập từ container cần theo tài liệu công cụ, có thể cần volume dùng chung, endpoint export hoặc bước shutdown/flush. Tránh lấy dữ liệu từ process chưa flush hoặc từ lần chạy trước.

### 6.3. Xác định module nào chịu trách nhiệm cho dòng mã

Một integration test có thể thực thi cả code của module gọi và module được gọi. Báo cáo tổng hợp cần ánh xạ dòng mã về module sở hữu source, không gán toàn bộ coverage cho module chứa test. Cách ánh xạ chính xác phụ thuộc project structure và analyzer.

## 7. Thiết kế pipeline CI cho nhiều loại test và nhiều module

Pipeline cần bảo đảm mọi báo cáo được tạo trước khi tổng hợp và scanner chạy trên cùng revision.

```mermaid
flowchart TD
    A[Checkout cùng commit] --> B[Build các module]
    B --> C[Unit test theo module]
    B --> D[Khởi chạy môi trường tích hợp]
    D --> E[Integration test]
    C --> F[Thu thập unit coverage reports]
    E --> G[Thu thập integration coverage reports]
    F --> H[Kiểm tra revision và source paths]
    G --> H
    H --> I[Merge execution data theo module]
    I --> J[Tạo report tổng hợp và report riêng]
    J --> K[Chạy scanner]
    K --> L[Server xử lý và đánh giá quality gate]
    L --> M[Publish kết quả cho PR]
```

Đây là luồng khái niệm. Một số dự án chạy unit và integration test tuần tự; một số chạy song song. Nếu chạy song song, cần dùng artifact và bước tổng hợp có dependency rõ ràng để scanner không chạy trước khi tất cả report bắt buộc sẵn sàng.

### 7.1. Tách job theo module hoặc loại test

Với monorepo lớn, có thể tạo job riêng cho mỗi module hoặc nhóm test. Ưu điểm là dễ phân quyền, chạy song song và điều tra lỗi. Đổi lại, pipeline phải quản lý artifact, commit metadata, đường dẫn và bước tổng hợp.

Một cấu trúc khái niệm:

```yaml
jobs:
  unit_shared:
    steps: [build_shared, run_unit_tests, upload_coverage]
  unit_catalog:
    steps: [build_catalog, run_unit_tests, upload_coverage]
  unit_order:
    steps: [build_order, run_unit_tests, upload_coverage]
  integration:
    steps: [start_services, run_integration_tests, collect_service_coverage]
  aggregate:
    needs: [unit_shared, unit_catalog, unit_order, integration]
    steps: [download_reports, validate_metadata, merge_coverage, run_scanner]
```

Đây là pseudocode, không phải cấu hình trực tiếp cho một nền tảng CI. Hãy chuyển thành cú pháp thực tế và bảo đảm các job phụ thuộc chỉ hoàn tất khi report được tải lên thành công.

### 7.2. Artifact phải gắn với cùng revision

Mỗi report hoặc execution data nên có metadata như:

- Commit SHA và branch.
- Module và loại test.
- Build/job ID.
- Phiên bản runtime, compiler và công cụ coverage.
- Đường dẫn source hoặc project root.
- Thời điểm tạo report.

Trước khi merge, bước aggregate nên kiểm tra các report thuộc cùng commit. Nếu một job retry hoặc lấy artifact cũ, cần phát hiện thay vì âm thầm trộn dữ liệu.

### 7.3. Xử lý job thất bại hoặc report thiếu

Nếu unit test của một module bắt buộc thất bại hoặc integration job không xuất được report, tổng coverage không còn đầy đủ theo phạm vi đã định. Pipeline cần báo trạng thái rõ ràng. Không tự bỏ report lỗi rồi công bố coverage tổng hợp như thể mọi suite đã chạy.

Tùy chính sách, CI có thể dừng bước aggregate, đánh dấu report incomplete hoặc cho phép một loại test không bắt buộc bị bỏ qua với lý do được ghi nhận. Quality gate không nên coi thiếu dữ liệu là bằng chứng coverage đạt.

## 8. Định dạng báo cáo và bước hợp nhất

Các công cụ coverage có thể xuất report XML, LCOV, JSON, HTML hoặc dữ liệu thực thi riêng. Một số định dạng phù hợp để xem; một số phù hợp để merge hoặc nhập vào analyzer.

| Loại dữ liệu | Vai trò |
|---|---|
| Execution data | Dữ liệu thực thi gốc hoặc trung gian, có thể dùng để merge |
| XML/LCOV/JSON coverage report | Dữ liệu có cấu trúc để nhập hoặc trao đổi theo schema |
| HTML report | Báo cáo trực quan cho người phát triển; thường không phải định dạng đầu vào scanner chính |
| Aggregate report | Kết quả đã hợp nhất từ các suite/module theo quy tắc công cụ |

Không phải mọi công cụ đều có thể merge trực tiếp mọi định dạng. Có trường hợp cần merge execution data trước rồi mới xuất XML; có trường hợp cần dùng report merger riêng; có trường hợp analyzer nhận danh sách nhiều report. Hãy theo đúng thứ tự do công cụ quy định.

### 8.1. Kiểm tra source mapping sau merge

Sau khi merge, xem log và báo cáo để xác nhận:

- Số module và source file được nhận diện hợp lý.
- Không có file bị lặp do đường dẫn khác nhau.
- Không có cảnh báo source file không tìm thấy.
- Test source không bị tính nhầm vào production coverage.
- Branch/line counters không bị mất hoặc tăng bất thường.
- Report không chứa dữ liệu của revision cũ.

### 8.2. Không merge báo cáo khác định nghĩa coverage

Không nên trộn line coverage với statement coverage, hoặc report branch coverage được tính theo các quy tắc khác nhau, rồi gọi kết quả là một tỷ lệ duy nhất. Nếu công cụ, ngôn ngữ hoặc phiên bản analyzer định nghĩa phần tử khác nhau, hãy giữ báo cáo riêng hoặc chuyển đổi bằng cơ chế được hỗ trợ.

## 9. Coverage theo module và coverage toàn dự án trong quality gate

Quality gate có thể đánh giá coverage toàn project hoặc coverage trên mã mới. Trong dự án nhiều module, cần xác định gate dùng số tổng hợp hay có điều kiện riêng theo module.

### 9.1. Khi chỉ dùng coverage tổng hợp

Một module lớn có coverage cao có thể che khuất module nhỏ có coverage rất thấp. Nếu module nhỏ xử lý quyền truy cập, thanh toán hoặc dữ liệu quan trọng, tỷ lệ tổng thể có thể không phản ánh đúng rủi ro.

Hãy xem thêm coverage theo module và đặt yêu cầu riêng cho thành phần quan trọng nếu công cụ/pipeline hỗ trợ. Mục tiêu không phải tạo thật nhiều gate, mà là bảo đảm thành phần có rủi ro cao không bị ẩn sau số tổng hợp.

### 9.2. Coverage mã mới ở từng module

Nếu các module có baseline hoặc nhịp phát hành riêng, phạm vi new code cũng có thể khác nhau. Cần xác định gate tính new code theo project chung, theo module hay theo branch. Đừng cộng tỷ lệ new code từ các module có baseline khác nhau nếu chưa xác định được mẫu số tương ứng.

### 9.3. Không dùng tổng coverage để suy ra chất lượng mọi loại test

Tổng coverage có thể cao nhờ integration test chạy nhiều code, nhưng unit test vẫn có thể thiếu kiểm tra logic cục bộ. Nếu nhóm yêu cầu unit test cho một số module, cần theo dõi unit coverage riêng hoặc kiểm tra test policy tương ứng. Một gate tổng hợp không tự chứng minh từng cấp độ test đạt mục tiêu.

## 10. Ví dụ đầy đủ: hợp nhất unit, integration và module coverage

Giả sử dự án có hai module `catalog` và `order`. Các báo cáo được tạo trên cùng commit và cùng định nghĩa line coverage.

**Bước 1 – Unit test:**

- `catalog` có 700/1.000 executable lines được cover.
- `order` có 600/1.000 executable lines được cover.

**Bước 2 – Integration test:**

- Integration test thực thi thêm 150 dòng trong `catalog`, trong đó 100 dòng đã được unit test cover.
- Integration test thực thi thêm 250 dòng trong `order`, trong đó 150 dòng đã được unit test cover.

**Bước 3 – Hợp nhất theo module:**

- `catalog`: 700 + (150 - 100) = 750 dòng covered, coverage 75%.
- `order`: 600 + (250 - 150) = 700 dòng covered, coverage 70%.

**Bước 4 – Tính toàn dự án:**

\[
C_{project} = \frac{750 + 700}{1000 + 1000} \times 100\% = 72{,}5\%
\]

Kết quả tổng hợp là 72,5%. Nếu cộng phần trăm unit và integration hoặc cộng số dòng mà không trừ overlap, kết quả sẽ bị sai. Nhóm vẫn nên lưu báo cáo riêng để thấy `catalog` và `order` có coverage khác nhau.

## 11. Lỗi thường gặp khi kết hợp coverage

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tổng coverage cao bất thường | Cộng số covered từ nhiều report trùng source | Kiểm tra merge logic và danh sách source file duy nhất |
| Tổng coverage thấp hơn từng module | Mẫu số gồm thêm source chưa có report hoặc source mapping sai | So sánh module inventory và report được nhập |
| Integration test chạy nhưng coverage service bằng 0 | Service process chưa được instrument hoặc chưa export execution data | Kiểm tra agent trong process/container và bước flush/export |
| Một file xuất hiện hai lần | Đường dẫn tuyệt đối/tương đối không thống nhất | Chuẩn hóa project root và source path |
| Module không có trong aggregate | Artifact chưa upload/download hoặc module bị loại khỏi scope | Kiểm tra job dependency và cấu hình report paths |
| Coverage đổi giữa các lần retry | Dùng artifact cũ hoặc test không ổn định | Kiểm tra build ID, commit SHA và dữ liệu workspace |
| Branch coverage giảm sau merge | Report khác loại, thiếu branch data hoặc tool merge sai | Kiểm tra định dạng và log merge branch counters |
| Test source làm tăng mẫu số | Cấu hình phân loại source/test sai | Kiểm tra test paths và production source scope |
| Gate pass dù integration job thiếu report | Pipeline bỏ qua dữ liệu thiếu | Kiểm tra điều kiện bắt buộc và trạng thái aggregate |

## 12. Quy trình thực hành triển khai

1. **Lập bản đồ module:** liệt kê production source, test source, dependency và nhóm sở hữu.
2. **Chọn test suite:** xác định unit, integration và E2E nào thuộc phạm vi coverage bắt buộc.
3. **Chọn công cụ:** xác minh công cụ coverage hỗ trợ ngôn ngữ, runtime, process và định dạng report.
4. **Chạy riêng từng suite:** tạo report riêng để hiểu coverage đóng góp từ mỗi loại test.
5. **Thu thập từ mọi module:** với test chạy nhiều service/process, bật instrumentation ở các thành phần cần đo.
6. **Chuẩn hóa metadata:** gắn commit, module, suite, build ID và source path.
7. **Hợp nhất bằng công cụ hỗ trợ:** merge execution data/report theo đúng hướng dẫn, giữ báo cáo riêng để điều tra.
8. **Kiểm tra tổng hợp:** xác nhận source file duy nhất, module, tử số, mẫu số và branch data.
9. **Nhập vào scanner:** cấu hình đúng report path/format và kiểm tra log import.
10. **Đánh giá gate:** xem coverage tổng, coverage mã mới và module quan trọng; không coi thiếu report là pass.
11. **Theo dõi xu hướng:** so sánh trên cùng phạm vi, revision và định nghĩa coverage.

## 13. Checklist trước khi công bố coverage tổng hợp

- [ ] Đã xác định rõ unit, integration và E2E suite nào được đưa vào phép đo.
- [ ] Báo cáo riêng của từng suite được tạo từ cùng commit.
- [ ] Tất cả module cần đo đều có source và report tương ứng.
- [ ] Integration test instrument đúng process/container chứa code sản phẩm.
- [ ] Execution data từ nhiều job được flush và thu thập đầy đủ.
- [ ] Báo cáo được merge bằng cơ chế chính thức của công cụ.
- [ ] Tỷ lệ được tính từ phần tử covered/total duy nhất, không cộng phần trăm.
- [ ] Module dùng chung hoặc source overlap được xử lý để tránh đếm trùng.
- [ ] Đường dẫn source được chuẩn hóa và ánh xạ đúng module.
- [ ] Production source và test source được phân loại riêng.
- [ ] Không trộn report khác revision, loại coverage hoặc định nghĩa công cụ.
- [ ] Báo cáo tổng hợp và báo cáo theo suite/module đều có thể truy vết.
- [ ] Scanner xác nhận đã nhập đúng các report.
- [ ] Job/test/report bắt buộc thiếu hoặc lỗi không bị coi là coverage đạt.
- [ ] Quality gate phản ánh đúng phạm vi tổng thể và module quan trọng.

## 14. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Unit test | Kiểm thử đơn vị nhỏ trong phạm vi cô lập |
| Integration test | Kiểm thử tương tác giữa các thành phần |
| End-to-end test | Kiểm thử luồng xuyên suốt qua hệ thống |
| Execution data | Dữ liệu ghi nhận phần mã đã được thực thi |
| Coverage report | Báo cáo độ bao phủ tạo từ execution data |
| Report merge | Hợp nhất dữ liệu/báo cáo theo quy tắc của công cụ |
| Aggregate coverage | Coverage tổng hợp trên phạm vi nhiều suite hoặc module |
| Module coverage | Coverage của một module riêng |
| Source mapping | Ánh xạ đường dẫn report về đúng source file/module |
| Instrumentation agent | Thành phần ghi nhận thực thi trong process/runtime |
| Artifact | Tệp đầu ra được lưu và chuyển giữa các job CI |
| Coverage overlap | Phần tử mã được thực thi trong nhiều suite/report |

Kết hợp unit test, integration test và coverage từ nhiều module giúp nhóm quan sát nhiều đường thực thi hơn, nhưng chỉ đáng tin khi dữ liệu được gắn cùng revision, ánh xạ đúng source và hợp nhất theo phần tử mã duy nhất. Hãy giữ báo cáo riêng để hiểu đóng góp của từng suite, dùng báo cáo tổng hợp để đánh giá phạm vi chung và xem coverage theo module để tránh thành phần yếu bị che khuất. Khi pipeline kiểm soát đầy đủ artifact, instrumentation và trạng thái report, coverage mới trở thành bằng chứng vững chắc cho phân tích liên tục và quality gate.
