# Thực thi kiểm tra tại máy cá nhân hoặc CI runner

Continuous Inspection có thể chạy trên máy của lập trình viên, trên CI runner hoặc kết hợp cả hai. Cách tổ chức phù hợp giúp phát hiện vấn đề gần thời điểm tạo mã, đồng thời bảo đảm mọi thay đổi đều được đánh giá trong một môi trường có thể kiểm soát.

Máy cá nhân và CI runner có vai trò khác nhau. Máy cá nhân giúp người viết nhận phản hồi nhanh trong lúc phát triển. CI runner cung cấp lần kiểm tra dùng làm căn cứ chung cho pull request, nhánh chính và quy trình phát hành. Hai nơi cần dùng cùng quy tắc, cách đo và lệnh kiểm tra cốt lõi để kết quả không mâu thuẫn.

## 1. Hai nơi thực thi và vai trò của từng nơi

### Kiểm tra trên máy cá nhân

Máy cá nhân là môi trường làm việc của lập trình viên. Công cụ kiểm tra có thể được gọi trực tiếp từ terminal, IDE, hook trước commit hoặc script của dự án.

Các kiểm tra phù hợp để chạy cục bộ thường gồm:

- Formatter và lint để phát hiện lỗi định dạng, quy tắc cú pháp hoặc mẫu mã không phù hợp.
- Unit test và một phần integration test có thời gian chạy ngắn.
- Phân tích tĩnh trên file hoặc module đang thay đổi.
- Tạo báo cáo coverage từ các bài kiểm thử cục bộ.
- Kiểm tra nhanh các chỉ số như complexity hoặc duplication nếu công cụ hỗ trợ.

Lợi ích chính là phản hồi đến khi người viết vẫn đang làm việc với đoạn mã đó. Lập trình viên có thể sửa ngay mà không phải chờ một pipeline từ xa hoàn tất.

Tuy nhiên, kết quả trên máy cá nhân có thể khác giữa các thành viên nếu phiên bản runtime, dependency, công cụ, cấu hình hoặc dữ liệu kiểm thử không đồng nhất. Máy cá nhân cũng có thể thiếu tài nguyên hoặc quyền truy cập cần thiết để chạy phân tích đầy đủ. Vì vậy, kết quả cục bộ hỗ trợ quá trình phát triển, còn CI cần thực hiện bộ kiểm tra chuẩn của dự án.

### Kiểm tra trên CI runner

CI runner là môi trường thực thi job do hệ thống CI điều phối. Runner có thể là máy ảo, container, máy vật lý hoặc một worker được cấp phát theo yêu cầu. Khi có push, pull request hoặc sự kiện đã cấu hình, hệ thống CI tạo job và gửi job tới runner phù hợp.

Runner thường thực hiện các công việc:

1. Lấy mã nguồn tại commit cần kiểm tra.
2. Cài đặt runtime, dependency và công cụ theo phiên bản đã khóa.
3. Chạy build và các bộ kiểm thử.
4. Tạo dữ liệu đầu vào cho phân tích, chẳng hạn báo cáo coverage.
5. Chạy scanner hoặc công cụ phân tích chất lượng.
6. Gửi kết quả và báo cáo tới nơi lưu trữ hoặc dịch vụ phân tích.
7. Trả trạng thái thành công hoặc thất bại về commit/pull request.

CI runner tạo ra một môi trường đánh giá có thể tái tạo và dùng chung cho cả nhóm. Đây thường là nơi nhóm đặt các điều kiện bắt buộc như build phải thành công, kiểm thử phải đạt và Quality Gate phải đáp ứng chính sách.

## 2. Phân biệt CI orchestrator, runner và dịch vụ phân tích

Trong một kiến trúc phổ biến, ba thành phần này có trách nhiệm riêng:

- **CI orchestrator:** Nhận sự kiện, đọc cấu hình pipeline, chia job, quản lý thứ tự phụ thuộc, theo dõi trạng thái và điều phối runner.
- **CI runner:** Thực thi các lệnh thực tế trong môi trường được cấp phát, bao gồm build, test, tạo báo cáo và chạy công cụ phân tích.
- **Dịch vụ phân tích chất lượng:** Quản lý rule, Quality Profile, Quality Gate, lưu kết quả phân tích, tính toán hoặc tổng hợp metrics và cung cấp báo cáo.

Công cụ phân tích có thể chạy ngay trong tiến trình trên runner, sau đó gửi kết quả tới dịch vụ trung tâm. Một số công cụ cũng hỗ trợ phân tích hoàn toàn cục bộ hoặc chỉ xuất báo cáo dạng file. Cách triển khai cụ thể tùy sản phẩm, nhưng cần làm rõ nơi nào thực thi phân tích và nơi nào lưu kết quả chuẩn.

### Sơ đồ kiến trúc tổng quát

```mermaid
flowchart LR
    DEV["Lập trình viên"] -->|Commit / Push / PR| VCS["Git repository"]
    DEV -->|Kiểm tra nhanh| LOCAL["Công cụ trên máy cá nhân"]
    LOCAL -->|Kết quả cục bộ| DEV
    VCS -->|Webhook / Event| CI["CI orchestrator"]
    CI -->|Cấp job| RUNNER["CI runner"]
    RUNNER --> SRC["Checkout commit"]
    SRC --> BUILD["Build và tests"]
    BUILD --> REPORT["Coverage / test reports"]
    REPORT --> SCAN["Scanner / static analysis"]
    SCAN --> QUALITY["Dịch vụ phân tích chất lượng"]
    QUALITY --> RULES["Rules / Quality Profile"]
    QUALITY --> GATE["Quality Gate và metrics"]
    GATE -->|Trạng thái / báo cáo| CI
    CI -->|Check result| PR["Pull request / Commit status"]
    PR --> DEV
```

Sơ đồ thể hiện một cách triển khai điển hình. Máy cá nhân có thể dùng cùng scanner và gửi kết quả tới dịch vụ trung tâm nếu công cụ hỗ trợ; cũng có thể chỉ chạy các kiểm tra nhanh. Runner và dịch vụ phân tích có thể nằm trong cùng hạ tầng hoặc được vận hành riêng.

Điểm cần giữ rõ là **runner thực thi job**, còn **orchestrator điều phối job**. Dịch vụ phân tích quản lý chính sách và kết quả inspection. Không nên đồng nhất cả ba thành một thành phần duy nhất khi thiết kế quyền truy cập hoặc xử lý lỗi.

## 3. Thiết kế cùng một bộ kiểm tra cho máy cá nhân và CI

Để tránh tình trạng “máy tôi chạy đạt nhưng CI thất bại”, nhóm nên chuẩn hóa cách gọi kiểm tra. Một cách hiệu quả là đặt các lệnh trong script hoặc task do dự án quản lý, sau đó để IDE, terminal và CI gọi lại các task đó.

Ví dụ, dự án có thể cung cấp các lệnh quy ước:

| Lệnh quy ước | Mục đích | Nơi chạy |
|---|---|---|
| `quality:quick` | Formatter, lint và kiểm tra nhanh | Máy cá nhân, CI |
| `quality:test` | Chạy test và tạo báo cáo coverage | Máy cá nhân, CI |
| `quality:inspect` | Chạy phân tích tĩnh với profile đã cấu hình | Máy cá nhân, CI |
| `quality:verify` | Chạy tập kiểm tra chuẩn trước khi merge | CI; có thể chạy cục bộ khi cần |

Tên lệnh trên chỉ là ví dụ quy ước; dự án cần ánh xạ chúng tới công cụ và hệ build đang sử dụng.

Các yếu tố nên được quản lý thống nhất gồm:

- Phiên bản runtime, compiler và package manager.
- Phiên bản dependency và công cụ phân tích.
- File cấu hình rule, exclusion và tham số phân tích.
- Cách chạy test và đường dẫn báo cáo coverage.
- Nhánh tham chiếu và định nghĩa phạm vi mã mới.
- Biến môi trường cần thiết, cùng cách cung cấp credential an toàn.

Nên lưu file khóa dependency và phiên bản công cụ trong repository hoặc cơ chế quản lý phiên bản phù hợp. Tránh phụ thuộc vào phiên bản “mới nhất” tự động thay đổi vì cùng một commit có thể nhận kết quả khác nhau theo thời điểm chạy.

### Ví dụ gọi chung từ terminal

Một dự án có thể cung cấp script wrapper để người viết và CI dùng cùng lệnh:

```bash
# Kiểm tra nhanh trước khi commit
./scripts/quality-quick.sh

# Chạy test và tạo báo cáo coverage
./scripts/quality-test.sh

# Chạy phân tích chất lượng theo cấu hình dự án
./scripts/quality-inspect.sh
```

Các tên script chỉ minh họa cách tổ chức. Khi áp dụng, nhóm cần tạo chúng dựa trên hệ build thực tế, bảo đảm mã thoát khác 0 khi một điều kiện bắt buộc thất bại và lưu báo cáo ở vị trí mà CI có thể thu thập.

## 4. Tổ chức pipeline trên CI runner

Một pipeline inspection nên có thứ tự rõ ràng để các bước sau nhận được đầu vào hợp lệ. Ví dụ, phân tích coverage cần có báo cáo coverage được tạo từ lần chạy test tương ứng với đúng commit.

Quy trình điển hình:

1. **Checkout:** Lấy đúng commit hoặc merge ref cần đánh giá. Ghi nhận SHA để liên kết kết quả.
2. **Chuẩn bị môi trường:** Cài runtime và dependency theo phiên bản đã khóa.
3. **Build:** Biên dịch hoặc đóng gói để xác nhận mã có thể được tạo thành artifact.
4. **Test:** Chạy các bộ kiểm thử và xuất báo cáo kết quả.
5. **Coverage:** Thu thập báo cáo coverage từ chính lần chạy test đó.
6. **Inspection:** Chạy scanner với cấu hình, profile và phạm vi phân tích phù hợp.
7. **Quality Gate:** Chờ hoặc truy vấn trạng thái gate theo cơ chế của công cụ.
8. **Publish:** Đưa báo cáo và trạng thái về pull request hoặc hệ thống theo dõi.
9. **Cleanup:** Xóa dữ liệu tạm, token và workspace nhạy cảm theo chính sách runner.

Có thể chạy build, một số bộ test và phân tích tĩnh song song nếu chúng độc lập. Tuy nhiên, bước phân tích coverage phải đợi báo cáo coverage tương ứng sẵn sàng. Quality Gate cũng cần đợi kết quả phân tích hoàn tất trước khi trả trạng thái cuối cùng.

### Ví dụ cấu hình pipeline minh họa

Đoạn dưới đây mô tả trình tự job theo cú pháp gần với workflow YAML. Các script là tên minh họa cần được thay bằng lệnh thật của repository:

```yaml
name: code-quality

on:
  pull_request:
  push:
    branches:
      - main

jobs:
  inspect:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Prepare toolchain
        run: ./scripts/ci-setup.sh

      - name: Build and test
        run: ./scripts/quality-test.sh

      - name: Run inspection
        run: ./scripts/quality-inspect.sh

      - name: Publish reports
        if: always()
        run: ./scripts/quality-publish-reports.sh
```

Ví dụ giúp hình dung cách gắn kiểm tra với pull request và nhánh chính. Trong hệ thống thực tế, cần chọn phiên bản action đã được tổ chức phê duyệt và pin theo commit SHA khi chính sách bảo mật yêu cầu. Cần cấu hình bước chờ Quality Gate và cách trả trạng thái thất bại phù hợp với công cụ đang dùng; một lệnh scanner hoàn tất chưa chắc có nghĩa gate đã đạt.

## 5. Đặt Quality Profile và Quality Gate ở đâu?

Quality Profile và Quality Gate thường được quản lý tập trung tại dịch vụ phân tích hoặc trong cấu hình được kiểm soát phiên bản, tùy khả năng của công cụ.

- **Quality Profile** xác định các rule áp dụng cho ngôn ngữ hoặc nhóm dự án, bao gồm tham số và mức độ của phát hiện.
- **Quality Gate** xác định điều kiện chấp nhận kết quả, ví dụ giới hạn phát hiện nghiêm trọng trên mã mới, coverage tối thiểu hoặc duplication tối đa theo mục tiêu của nhóm.
- **Scanner** nhận cấu hình hoặc tham chiếu profile, phân tích mã trong workspace của runner rồi gửi kết quả.
- **Quality service** tổng hợp kết quả và đánh giá gate, sau đó trả trạng thái cho pipeline.

Không nên tạo một profile tùy biến trên từng máy cá nhân mà không đồng bộ với chuẩn của nhóm. Nếu công cụ cho phép profile cục bộ, cấu hình đó nên phục vụ thử nghiệm và cần được phân biệt với cấu hình dùng để quyết định merge.

Với hệ thống có nợ kỹ thuật, nhóm thường đặt điều kiện gate trên mã mới để tránh làm tăng vấn đề trong từng pull request. Phân tích toàn bộ mã nguồn vẫn có ích cho báo cáo hiện trạng và kế hoạch cải thiện. Phạm vi mã mới, nhánh tham chiếu và khoảng thời gian phải được cấu hình nhất quán giữa các lần chạy.

## 6. Tạo và truyền các báo cáo đầu vào

Không phải mọi metrics đều được scanner suy ra trực tiếp từ mã nguồn. Một số kết quả cần dữ liệu từ công cụ khác.

### Coverage

Coverage thường cần chạy test có tích hợp công cụ đo độ bao phủ. Test tạo ra báo cáo theo định dạng mà công cụ inspection hỗ trợ. Scanner sau đó đọc báo cáo này để liên kết coverage với mã nguồn.

Cần bảo đảm:

- Test và scanner sử dụng cùng commit.
- Báo cáo được tạo trước bước phân tích.
- Đường dẫn báo cáo đúng với cấu hình scanner.
- Báo cáo không bị giữ lại từ lần chạy trước trong workspace tái sử dụng.
- Nếu test thất bại, pipeline xử lý trạng thái theo chính sách đã định, tránh báo cáo coverage thiếu bị hiểu là kết quả đầy đủ.

Coverage cao không tự chứng minh test có chất lượng. Nhóm cần review assertion, dữ liệu kiểm thử và các trường hợp biên.

### Duplication

Công cụ phân tích thường so sánh cấu trúc hoặc đoạn mã theo thuật toán riêng để phát hiện duplication. Cách đo có thể bỏ qua khác biệt nhỏ như tên biến hoặc định dạng. Không nên giả định mọi công cụ đều tính tỷ lệ duplication giống nhau.

Khi chạy trên CI, cần giữ phạm vi file và exclusion nhất quán. Nếu loại trừ file sinh tự động hoặc mã vendor, hãy ghi rõ lý do và quản lý danh sách loại trừ như một phần cấu hình.

### Complexity

Complexity có thể được tính ở cấp hàm, phương thức, lớp hoặc cấu trúc khác tùy công cụ. Scanner cần nhận đúng ngôn ngữ, phiên bản parser và mã nguồn. Kết quả nên được xem cùng bối cảnh nghiệp vụ; một con số complexity cao là tín hiệu để review chứ không tự động chứng minh thiết kế sai.

## 7. Bảo mật và độ tin cậy của runner

CI runner có thể truy cập mã nguồn, dependency, artifact và đôi khi cả token hoặc credential. Thiết kế runner cần giới hạn quyền để một pull request không đáng tin cậy không thể sử dụng tài nguyên của tổ chức ngoài phạm vi cho phép.

Các nguyên tắc quan trọng:

- **Quyền tối thiểu:** Chỉ cấp quyền đọc repository, ghi trạng thái hoặc truy cập dịch vụ phân tích khi job thực sự cần.
- **Quản lý secret:** Lấy token từ secret store của CI; không ghi token trong YAML, script, log hoặc file cấu hình được commit.
- **Phân biệt nguồn kích hoạt:** Pull request từ fork hoặc nguồn không tin cậy không nên nhận secret có quyền ghi hoặc triển khai.
- **Runner dùng một lần:** Ưu tiên runner ephemeral hoặc workspace được làm sạch giữa các job để tránh dữ liệu của job trước ảnh hưởng job sau.
- **Pin dependency và action:** Kiểm soát phiên bản action, image, plugin và package; rà soát nguồn tải xuống.
- **Giới hạn mạng:** Chỉ cho phép kết nối tới các registry, kho artifact và dịch vụ cần thiết.
- **Bảo vệ log và artifact:** Không in biến môi trường nhạy cảm; giới hạn người có quyền tải báo cáo chứa đường dẫn, mã nguồn hoặc thông tin nội bộ.
- **Không thực thi script không tin cậy với quyền đặc biệt:** Review cách CI xử lý cấu hình pipeline và mã do pull request cung cấp.

Nếu cần gửi kết quả phân tích tới dịch vụ trung tâm, token nên có quyền và phạm vi tối thiểu. Việc tải hoặc thực thi script từ pull request cần được đánh giá kỹ, đặc biệt khi job có quyền truy cập secret.

## 8. Xử lý các tình huống thường gặp

| Tình huống | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Máy cá nhân đạt nhưng CI thất bại | Khác phiên bản runtime, dependency, biến môi trường hoặc lệnh chạy | So sánh phiên bản, lockfile, cấu hình và lệnh thực tế; chạy lại bằng container/toolchain của CI nếu có |
| CI báo coverage bằng 0 hoặc thiếu dữ liệu | Test không tạo report, sai đường dẫn hoặc scanner chạy trước test | Kiểm tra log test, file báo cáo, định dạng và thứ tự các bước |
| Scanner chạy xong nhưng Quality Gate chưa có trạng thái | Phân tích phía dịch vụ còn xử lý hoặc pipeline chưa chờ kết quả | Kiểm tra task ID, trạng thái xử lý và bước chờ gate |
| Kết quả giữa hai lần chạy khác nhau | Profile, rule, baseline, dependency hoặc phiên bản scanner thay đổi | Kiểm tra cấu hình và phiên bản gắn với từng lần phân tích |
| Job thất bại do timeout | Runner thiếu tài nguyên, tải dependency chậm hoặc phân tích quá lớn | Xem log và thời gian từng bước; tối ưu cache, tài nguyên và phạm vi chạy |
| Phân tích cục bộ không gửi được kết quả | Thiếu quyền, token hết hạn, sai URL hoặc dịch vụ không truy cập được | Kiểm tra cấu hình kết nối và quyền; không đưa token vào log để chẩn đoán |
| Cảnh báo chỉ xuất hiện trên CI | CI phân tích đầy đủ hơn, dùng profile khác hoặc nhận thêm dữ liệu | So sánh profile, phạm vi mã mới, file exclusion và báo cáo đầu vào |

Khi điều tra lỗi, cần phân biệt lỗi thực thi pipeline với lỗi chất lượng mã. Runner có thể không tải được dependency hoặc không kết nối được dịch vụ phân tích; đây là lỗi hạ tầng hoặc cấu hình. Một Quality Gate thất bại sau khi phân tích hoàn tất mới là kết quả đánh giá chất lượng theo điều kiện đã đặt.

## 9. Chọn chiến lược thực thi phù hợp

Không phải dự án nào cũng cần chạy toàn bộ phân tích trên máy cá nhân. Có thể chọn chiến lược theo thời gian phản hồi, tài nguyên và mức độ rủi ro:

| Chiến lược | Khi phù hợp | Lưu ý |
|---|---|---|
| Chủ yếu chạy cục bộ | Dự án nhỏ, công cụ nhẹ, nhóm cần phản hồi nhanh | Vẫn nên có CI để xác minh thống nhất trước merge |
| Cục bộ nhanh, CI đầy đủ | Phần lớn dự án có pull request và pipeline | Cần dùng chung script và cấu hình để giảm chênh lệch |
| Phân tích tập trung trên CI | Phân tích nặng, cần quyền truy cập hoặc tài nguyên đặc biệt | Cung cấp hướng dẫn chạy kiểm tra nhanh cục bộ để người viết không phải chờ mọi lần |
| Kết hợp runner tự quản lý và dịch vụ phân tích tập trung | Mã nguồn hoặc dependency cần ở trong mạng riêng | Cần quản lý cập nhật runner, quyền truy cập và khả năng mở rộng |

Một cách khởi đầu thực tế là chạy formatter, lint và unit test nhanh trên máy cá nhân; chạy build, test đầy đủ, phân tích mã mới và Quality Gate trên CI. Sau khi quan sát thời gian chạy và lỗi thường gặp, nhóm có thể đưa thêm kiểm tra phù hợp về máy cá nhân hoặc tách job nặng sang runner chuyên dụng.

## 10. Checklist thiết kế triển khai

- [ ] Nhóm đã xác định kiểm tra nào chạy cục bộ và kiểm tra nào bắt buộc trên CI.
- [ ] Máy cá nhân và CI dùng cùng phiên bản toolchain, dependency và cấu hình cốt lõi.
- [ ] CI runner lấy đúng commit và liên kết kết quả với SHA tương ứng.
- [ ] Test tạo báo cáo coverage trước khi scanner đọc báo cáo.
- [ ] Scanner dùng đúng Quality Profile và phạm vi mã mới.
- [ ] Pipeline chờ kết quả Quality Gate trước khi quyết định trạng thái cuối cùng.
- [ ] Kết quả được hiển thị trên commit hoặc pull request với lý do đủ rõ.
- [ ] Runner có quyền tối thiểu, secret được bảo vệ và workspace được làm sạch.
- [ ] Nhóm phân biệt lỗi hạ tầng với phát hiện chất lượng.
- [ ] Có cách theo dõi thời gian chạy, độ ổn định và xu hướng metrics.

## Kết luận

Thực thi Continuous Inspection trên máy cá nhân giúp lập trình viên nhận phản hồi sớm trong lúc viết mã. CI runner cung cấp môi trường kiểm tra chuẩn, có thể lặp lại và là căn cứ chung cho pull request hoặc nhánh chính. CI orchestrator điều phối job, runner thực thi lệnh, còn dịch vụ phân tích quản lý rule, Quality Profile, Quality Gate và kết quả.

Khi chuẩn hóa toolchain, script, báo cáo đầu vào, phạm vi phân tích và quyền truy cập, nhóm có thể giữ kết quả nhất quán giữa máy cá nhân và CI. Nhờ đó, coverage, duplication, complexity và các cảnh báo khác trở thành tín hiệu đáng tin cậy để cải thiện chất lượng mã theo từng thay đổi.

