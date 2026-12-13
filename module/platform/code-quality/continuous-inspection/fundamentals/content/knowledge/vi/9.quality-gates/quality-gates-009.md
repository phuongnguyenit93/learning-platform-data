# Phân biệt build thành công, scanner thành công và cổng đạt

Trong pipeline CI, các trạng thái build, scanner và quality gate thường xuất hiện gần nhau nên dễ bị hiểu là cùng một kết quả. Thực tế, mỗi trạng thái trả lời một câu hỏi khác nhau: **build thành công** cho biết dự án đã được build theo quy trình; **scanner thành công** cho biết bước phân tích đã chạy và hoàn tất việc tạo/gửi kết quả theo cấu hình; **quality gate đạt** cho biết kết quả phân tích đáp ứng các điều kiện chất lượng đã đặt ra.

Một pipeline đáng tin cậy cần theo dõi cả ba trạng thái và hiểu quan hệ phụ thuộc giữa chúng. Build xanh không chứng minh mã không có vấn đề chất lượng. Scanner chạy xong không có nghĩa quality gate đạt. Quality gate đạt cũng không thay thế yêu cầu build và test phải thành công trước khi merge. Phân biệt rõ giúp nhóm chẩn đoán đúng nguyên nhân CI thất bại, tránh bỏ qua lỗi và thiết lập điều kiện merge phù hợp.

## 1. Ba câu hỏi khác nhau trong một pipeline

| Trạng thái | Câu hỏi được trả lời | Bằng chứng điển hình |
|---|---|---|
| Build thành công | Mã có được biên dịch/đóng gói hoặc kiểm tra build thành công trong môi trường này không? | Exit code của build, artifact, log build |
| Scanner thành công | Công cụ phân tích có chạy đúng, đọc đầu vào và hoàn tất bước phân tích/gửi kết quả không? | Scanner exit code, log, task ID hoặc xác nhận upload |
| Quality gate đạt | Các measures và issue đã phân tích có thỏa điều kiện chất lượng được cấu hình không? | Trạng thái gate và các điều kiện pass/fail |

Ba trạng thái có thể phụ thuộc nhau nhưng không đồng nghĩa. Build thường là đầu vào cho scanner đối với ngôn ngữ cần thông tin biên dịch. Scanner có thể gửi gói phân tích lên server, sau đó server xử lý và tính gate. Một lỗi ở bất kỳ bước nào cần được phân loại đúng để người phát triển biết nên sửa mã, sửa cấu hình hay điều tra hệ thống phân tích.

## 2. Build thành công có nghĩa gì?

Build là quá trình chuẩn bị phần mềm từ mã nguồn và dependency. Tùy hệ sinh thái, bước này có thể biên dịch, kiểm tra kiểu, xử lý tài nguyên, đóng gói hoặc chạy các tác vụ xác minh được khai báo trong build tool.

Build được xem là thành công khi lệnh build kết thúc với trạng thái thành công theo quy ước của công cụ và các đầu ra bắt buộc được tạo đúng. Ví dụ:

```bash
# Java với Maven Wrapper
./mvnw clean verify

# Java với Gradle Wrapper
./gradlew clean check

# Node.js
npm ci
npm run build
```

Đây là các ví dụ theo hệ sinh thái; dự án cần dùng lệnh chuẩn được repository quy định. Trên Windows, wrapper có thể có phần mở rộng `.cmd` hoặc `.bat`.

### 2.1. Build thành công chứng minh điều gì?

Tùy lệnh được cấu hình, build thành công có thể cho thấy:

- Mã biên dịch hoặc bundle được theo cấu hình.
- Dependency cần thiết đã được giải quyết.
- Các bước build bắt buộc hoàn tất.
- Artifact cần thiết được tạo.
- Các tác vụ kiểm tra được gắn trong build lifecycle đã đạt.

Phạm vi bằng chứng phụ thuộc lệnh thực tế. Ví dụ, `npm run build` không mặc nhiên chạy unit test nếu script build không gọi test. Tương tự, một lệnh compile riêng không chứng minh test suite đã chạy.

### 2.2. Build thành công không chứng minh điều gì?

Build thành công không tự chứng minh:

- Logic nghiệp vụ đúng với mọi trường hợp.
- Test đã bao phủ đầy đủ các nhánh quan trọng.
- Không có bug, vulnerability hoặc code smell.
- Duplication và complexity nằm trong ngưỡng nhóm mong muốn.
- Quality gate đã được server đánh giá và đạt.

Mã có thể biên dịch hoàn hảo nhưng vẫn chứa điều kiện sai, xử lý dữ liệu không an toàn hoặc cấu trúc khó bảo trì. Vì vậy, build là một cổng xác minh cần thiết nhưng chỉ là một phần của quy trình chất lượng.

## 3. Scanner thành công có nghĩa gì?

Scanner là công cụ thu thập và phân tích thông tin chất lượng mã. Tùy sản phẩm, scanner có thể phân tích source tại runner, đọc dữ liệu build và báo cáo test/coverage, tạo gói phân tích rồi gửi lên máy chủ để xử lý tiếp.

Scanner thành công thường có nghĩa bước thực thi scanner kết thúc theo trạng thái thành công: cấu hình hợp lệ, các đầu vào bắt buộc được đọc, phân tích cục bộ hoàn tất và dữ liệu được tạo hoặc gửi theo chế độ đang dùng.

Ví dụ lệnh mang tính minh họa:

```bash
quality-scanner \
  -Dproject.key=order-service \
  -Danalysis.sources=src/main
```

Tên lệnh và tham số thực tế phụ thuộc sản phẩm. Không dùng ví dụ này như cú pháp chung cho mọi scanner.

### 3.1. Scanner thành công chứng minh điều gì?

Khi bước scanner thực sự hoàn tất theo hợp đồng của công cụ, log có thể cho thấy:

- Scanner khởi tạo và đọc cấu hình thành công.
- Project, source và ngôn ngữ được nhận diện.
- Các bước phân tích cục bộ cần thiết đã chạy.
- Báo cáo test/coverage hoặc dữ liệu build được đọc nếu đã cấu hình.
- Gói phân tích đã được tạo và/hoặc gửi lên server theo chế độ chạy.
- Server đã tiếp nhận yêu cầu nếu công cụ báo xác nhận upload.

Phải đọc log và tài liệu công cụ để biết trạng thái thành công bao gồm đến đâu. Trong một số kiến trúc, scanner có thể kết thúc sau khi server tiếp nhận tác vụ, trong khi server vẫn đang xử lý bất đồng bộ.

### 3.2. Scanner thành công không chứng minh quality gate đạt

Scanner có thể phân tích thành công và phát hiện nhiều vấn đề hợp lệ. Ví dụ, scanner chạy xong, gửi kết quả đầy đủ, nhưng kết quả chứa 2 vulnerability mới trong khi quality gate yêu cầu không có vulnerability mới. Khi đó scanner thành công nhưng gate fail.

Đây không phải lỗi thực thi scanner. Đây là kết quả chính sách chất lượng: hệ thống đã phân tích được và xác định kết quả chưa đáp ứng yêu cầu.

### 3.3. Phân biệt upload thành công và xử lý hoàn tất

Một số nền tảng dùng xử lý server bất đồng bộ. Luồng có thể là:

1. Scanner gửi gói phân tích.
2. Server xác thực và trả task ID hoặc xác nhận tiếp nhận.
3. Server đưa tác vụ vào hàng đợi và xử lý.
4. Server lưu issue/measures và đánh giá quality gate.
5. CI truy vấn hoặc nhận kết quả cuối cùng.

Thông báo “submitted” hoặc “accepted” chỉ xác nhận server đã nhận yêu cầu, không nhất thiết xác nhận phân tích đã hoàn tất. CI cần chờ đúng task và lấy kết quả gate cuối cùng nếu gate là điều kiện merge.

## 4. Quality gate đạt có nghĩa gì?

Quality gate là tập điều kiện chất lượng được áp dụng lên kết quả phân tích. Các điều kiện thường có thể liên quan đến issue mới, severity, coverage, duplication hoặc các measures khác mà sản phẩm hỗ trợ.

Quality gate đạt (passed) có nghĩa các điều kiện được cấu hình đã thỏa tại lần phân tích và phạm vi tương ứng. Gate không phải là lời khẳng định rằng phần mềm hoàn toàn không có lỗi; nó chỉ cho biết kết quả đáp ứng chính sách đã chọn.

Ví dụ một gate minh họa:

| Điều kiện | Ngưỡng | Kết quả ví dụ |
|---|---:|---:|
| Vulnerability mới mức nghiêm trọng cao | 0 | 0 – đạt |
| Coverage trên mã mới | Tối thiểu 80% | 86% – đạt |
| Duplication trên mã mới | Tối đa 3% | 2,1% – đạt |
| Issue blocker mới | 0 | 1 – không đạt |

Trong ví dụ, scanner có thể chạy thành công và server có thể xử lý xong, nhưng gate không đạt vì có một blocker mới. Các ngưỡng chỉ là minh họa; nhóm phải xác định ngưỡng theo chính sách, công cụ và rủi ro của dự án.

### 4.1. Gate đánh giá chính sách đã cấu hình

Quality gate không tự biết mọi yêu cầu nghiệp vụ. Nếu gate chỉ kiểm tra coverage và duplication, việc gate pass không chứng minh không có vulnerability. Nếu gate chỉ xét mã mới, issue cũ vẫn có thể tồn tại mà không làm gate fail.

Do đó, cần đọc danh sách điều kiện thực tế và phạm vi của chúng: toàn bộ project hay mã mới, nhánh nào, loại issue nào, mức severity nào và baseline nào. Không suy ra mức bảo đảm vượt quá những điều kiện đã cấu hình.

### 4.2. Gate pass không thay thế build và test

Một hệ thống có thể đánh giá quality gate từ dữ liệu phân tích đã gửi trước đó hoặc từ một pipeline mà build/test được cấu hình riêng. Nếu CI không thiết lập dependency đúng, trạng thái gate có thể pass trong khi build của revision hiện tại thất bại hoặc chưa chạy.

Vì vậy, điều kiện merge nên yêu cầu riêng các check cần thiết như build, test, scanner/analysis completion và quality gate. Cách kết hợp cụ thể phụ thuộc nền tảng CI và quy tắc bảo vệ nhánh.

## 5. Ba trạng thái có thể kết hợp như thế nào?

Không nên gộp mọi kết quả vào một nhãn “CI xanh” nếu cần điều tra hoặc audit. Bảng sau mô tả các tình huống phổ biến:

| Build | Scanner | Quality gate | Diễn giải |
|---|---|---|---|
| Thành công | Thành công | Đạt | Các bước đã cấu hình đều hoàn tất và gate thỏa điều kiện |
| Thành công | Thành công | Không đạt | Mã build được; phân tích chạy được; kết quả vi phạm một hay nhiều điều kiện gate |
| Thành công | Thất bại | Chưa có kết quả | Build xong nhưng phân tích lỗi, chưa thể kết luận gate |
| Thất bại | Chưa chạy | Chưa có kết quả | Pipeline dừng trước scanner do build hoặc bước phụ thuộc thất bại |
| Thành công | Đã gửi, server đang xử lý | Đang chờ | Chưa được coi là gate pass/fail cuối cùng |
| Thành công | Thành công | Không xác định/không có dữ liệu | Cần điều tra task, report, project mapping hoặc trạng thái server |
| Thất bại | Thành công | Đạt | Có thể xảy ra nếu pipeline chạy song song hoặc gate dựa trên dữ liệu khác; điều kiện merge vẫn phải xem build fail |

Các tên trạng thái có thể khác nhau giữa nền tảng. “Chưa có kết quả”, “pending”, “cancelled”, “skipped” hoặc “unknown” cần được xử lý riêng; không tự chuyển chúng thành pass.

## 6. Thiết kế pipeline để giữ đúng thứ tự và trạng thái

Một pipeline kiểm tra chất lượng có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Checkout đúng revision] --> B[Build]
    B --> C{Build thành công?}
    C -->|Không| X[Đánh dấu build failed]
    C -->|Có| D[Chạy test và tạo báo cáo]
    D --> E[Chạy scanner]
    E --> F{Scanner thực thi thành công?}
    F -->|Không| Y[Đánh dấu analysis failed]
    F -->|Có| G[Gửi gói phân tích]
    G --> H[Chờ server xử lý]
    H --> I[Đọc quality gate]
    I --> J{Gate đạt?}
    J -->|Không| Z[Đánh dấu gate failed]
    J -->|Có| K[Publish các check thành công]
```

Đây là luồng tuần tự đơn giản. Pipeline thực tế có thể chạy một số job song song, nhưng cần bảo đảm scanner dùng đúng revision và đúng artifact từ build/test. Nếu scanner cần binary hoặc coverage report, các đầu vào đó phải sẵn sàng trước khi phân tích.

### 6.1. Gắn kết quả với đúng revision

Mỗi lần chạy cần ghi nhận commit SHA, branch, PR và task ID nếu có. Khi PR được cập nhật, pipeline phải chờ kết quả của lần phân tích mới. Không dùng gate status từ commit trước để đánh dấu PR hiện tại đã đạt.

### 6.2. Chờ server xử lý đến trạng thái cuối

Nếu server xử lý bất đồng bộ, hãy dùng cơ chế polling, webhook hoặc integration chính thức. Có thể đặt timeout hợp lý và xử lý trạng thái lỗi rõ ràng. Không nên kết thúc pipeline ngay sau khi scanner báo upload thành công nếu quality gate là điều kiện bắt buộc.

### 6.3. Ánh xạ trạng thái vào CI check riêng biệt

Nên đặt tên các check rõ nghĩa, ví dụ:

- `build-and-test` – build và test.
- `code-analysis` – scanner thực thi và gửi phân tích.
- `quality-gate` – kết quả chính sách chất lượng.

Tên cụ thể tùy nền tảng. Mục đích là để người review biết check nào thất bại và bước nào cần xử lý. Nếu chỉ có một check tổng hợp, log cần nêu rõ giai đoạn thất bại.

### 6.4. Quy định xử lý khi thiếu dữ liệu

Nếu scanner không tạo được report hoặc server không trả trạng thái gate, pipeline không có đủ bằng chứng để khẳng định gate đạt. Với check bắt buộc, nhóm thường cần giữ trạng thái pending/failed hoặc yêu cầu điều tra theo chính sách đã thống nhất. Không nên mặc định thiếu dữ liệu là pass.

## 7. Chẩn đoán theo trạng thái thất bại

Chẩn đoán hiệu quả bắt đầu bằng việc xác định bước đầu tiên thất bại, không chỉ nhìn màu tổng thể của pipeline.

### 7.1. Build thất bại

Nguyên nhân thường gặp:

- Lỗi biên dịch hoặc kiểm tra kiểu.
- Dependency không tải được hoặc lockfile không đồng bộ.
- Phiên bản runtime/SDK không phù hợp.
- Build script hoặc biến môi trường bị thiếu.
- Test được gắn trong build lifecycle thất bại.

Hướng kiểm tra: đọc log build đầu tiên có lỗi, xác nhận runtime và dependency, chạy lại lệnh chuẩn trong môi trường tương đương. Scanner chưa chạy thì chưa thể kết luận về quality gate của revision đó.

### 7.2. Scanner thất bại

Nguyên nhân thường gặp:

- Sai project key, đường dẫn source hoặc cấu hình scanner.
- Analyzer không nhận diện được ngôn ngữ hoặc phiên bản.
- Thiếu binary/build metadata với ngôn ngữ cần biên dịch.
- Coverage report sai định dạng hoặc đường dẫn.
- Token hết hạn, thiếu quyền hoặc server không truy cập được.
- Lỗi plugin, phiên bản scanner hoặc lỗi nội bộ.

Hướng kiểm tra: xem log scanner để biết lỗi xảy ra khi khởi tạo, đọc source, import report, tạo gói hay upload. Xác nhận task ID nếu server đã nhận yêu cầu. Scanner fail không đồng nghĩa gate fail; có thể chưa có kết quả gate để đánh giá.

### 7.3. Quality gate không đạt

Nguyên nhân có thể là:

- Issue mới vượt giới hạn hoặc có severity bị cấm.
- Coverage trên mã mới thấp hơn ngưỡng.
- Duplication hoặc complexity vượt điều kiện.
- Baseline/branch mapping khiến phạm vi mã mới khác dự kiến.
- Profile vừa thay đổi và tạo thêm issue hợp lệ.

Hướng kiểm tra: mở chi tiết điều kiện gate, xác định measure và giá trị thực tế, xem issue mới cùng vị trí, sau đó kiểm tra baseline và profile. Nếu scanner và server xử lý thành công, đây thường là kết quả chính sách cần khắc phục trong mã hoặc cấu hình đã được phê duyệt.

### 7.4. Không có trạng thái gate

Nguyên nhân có thể là scanner chỉ tạo báo cáo cục bộ, upload chưa thành công, server đang xử lý, task ID không được chuyển cho bước chờ, hoặc CI truy vấn nhầm project/branch. Kiểm tra log upload, task ID, trạng thái server và commit SHA. Không tự suy diễn trạng thái pass từ việc job scanner kết thúc với exit code 0.

## 8. Ví dụ thực tế: scanner xanh nhưng gate đỏ

Một PR thay đổi luồng xác thực đơn hàng. Pipeline thực hiện:

1. Build thành công và tạo artifact.
2. Test bắt buộc chạy và pass, coverage report được tạo.
3. Scanner đọc source và coverage, hoàn tất phân tích, gửi dữ liệu lên server.
4. Server xử lý xong, phát hiện một vulnerability mới mức cao và coverage mã mới 76%.
5. Quality gate yêu cầu không có vulnerability mới mức cao và coverage tối thiểu 80%, nên gate không đạt.

Trạng thái đúng của lần chạy:

| Check | Trạng thái | Ý nghĩa |
|---|---|---|
| Build | Pass | Mã build thành công |
| Tests | Pass | Các test được cấu hình đã đạt |
| Scanner | Pass | Phân tích và gửi kết quả thành công |
| Server processing | Complete | Máy chủ đã xử lý task |
| Quality gate | Fail | Hai điều kiện chất lượng chưa đạt |
| PR merge check | Fail/Blocked theo chính sách | PR chưa đáp ứng tất cả điều kiện bắt buộc |

Nhóm cần xử lý vulnerability, bổ sung test cho mã mới hoặc xem xét baseline/report nếu có bằng chứng cấu hình sai. Không nên sửa pipeline để biến scanner pass thành gate pass; hai trạng thái phản ánh hai việc khác nhau.

## 9. Ví dụ: gate đạt nhưng build thất bại

Giả sử pipeline có các job chạy song song. Job phân tích dùng kết quả của một lần build trước hoặc một luồng phân tích độc lập và trả gate pass. Trong khi đó, job build của commit hiện tại thất bại do lỗi biên dịch.

Kết quả gate pass chỉ nói rằng dữ liệu mà server đánh giá đáp ứng các điều kiện gate. Nó không chứng minh commit hiện tại build được nếu dữ liệu phân tích không gắn đúng revision hoặc build check hiện tại thất bại.

Để tránh tình huống này:

- Bảo đảm scanner và build gắn với cùng commit SHA.
- Nếu analyzer cần binary, phụ thuộc trực tiếp vào artifact của build hiện tại.
- Cấu hình merge protection yêu cầu build/test và gate đều đạt.
- Không tái sử dụng gate status từ lần chạy hoặc revision cũ.

## 10. Thiết lập chính sách merge

Một repository thường có nhiều check. Nhóm cần xác định check nào là bắt buộc và ý nghĩa của mỗi check.

| Check | Có thể đặt bắt buộc khi | Mục đích |
|---|---|---|
| Build | Mọi thay đổi cần build được | Ngăn tích hợp mã không build được |
| Unit/integration tests | Test là một phần xác minh bắt buộc | Ngăn thay đổi làm hỏng hành vi đã kiểm thử |
| Scanner execution | Phân tích phải hoàn tất cho mỗi PR | Bảo đảm có dữ liệu phân tích mới |
| Quality gate | Chính sách chất lượng cần chặn merge | Ngăn thay đổi vi phạm điều kiện đã thống nhất |
| Review approval | Repository yêu cầu review | Bảo đảm thay đổi được con người xem xét |

Không phải mọi check đều phù hợp để bắt buộc ở mọi nhánh. Tuy nhiên, nếu một check được tuyên bố là điều kiện merge, phải bảo đảm CI thực sự chờ trạng thái cuối và xử lý pending/unknown một cách rõ ràng.

### 10.1. Fail-open và fail-closed

Khi server phân tích không khả dụng hoặc trạng thái gate không xác định, nhóm phải có chính sách rõ:

- **Fail-closed:** không cho merge khi thiếu kết quả bắt buộc. Cách này bảo đảm không bỏ qua kiểm tra, nhưng có thể làm gián đoạn khi dịch vụ phân tích gặp sự cố.
- **Fail-open:** cho phép quy trình tiếp tục theo ngoại lệ đã phê duyệt khi hệ thống phân tích không khả dụng. Cần ghi nhận lý do, người phê duyệt và thực hiện phân tích bù sau đó.

Không nên vô tình fail-open chỉ vì pipeline kết thúc sớm hoặc không đọc được gate status. Nếu cho phép ngoại lệ, hãy làm nó minh bạch và có thể audit.

### 10.2. Gate pass không có nghĩa không còn issue

Một quality gate có thể chỉ đặt ngưỡng cho mã mới. Vì vậy, project vẫn có thể có issue cũ, code smell hoặc duplication tồn tại mà gate vẫn pass. Điều đó không nhất thiết là sai: có thể nhóm đang ngăn vấn đề mới và xử lý backlog theo kế hoạch. Nhưng dashboard và thông điệp PR cần nói rõ phạm vi gate để người review không hiểu quá mức.

## 11. Các trạng thái và bằng chứng cần lưu

Để truy vết một lần chạy, nên lưu metadata đủ để liên kết build, scanner và gate:

| Dữ liệu | Dùng để |
|---|---|
| Repository, project key | Xác định project được kiểm tra |
| Commit SHA, branch, PR ID | Xác định chính xác revision và phạm vi thay đổi |
| Build ID và artifact | Truy vết kết quả build/test |
| Scanner version và cấu hình | Giải thích cách phân tích được thực hiện |
| Profile/rule revision nếu có | Giải thích tập rule áp dụng |
| Analysis task ID | Theo dõi xử lý trên server |
| Scanner exit status và log | Xác định scanner thực thi thành công hay thất bại |
| Quality gate status và điều kiện | Xác định chính sách đạt hay không đạt |
| Timestamp | Sắp xếp các sự kiện và xác định kết quả mới nhất |

Khi so sánh hai lần chạy, đối chiếu cả commit và cấu hình. Nếu source không đổi nhưng gate thay đổi, nguyên nhân có thể nằm ở profile, rule, baseline hoặc gate condition.

## 12. Checklist trước khi dùng quality gate để chặn merge

- [ ] Build được chạy trên đúng commit và trạng thái được công bố riêng.
- [ ] Test bắt buộc chạy theo pipeline và có kết quả rõ ràng.
- [ ] Scanner dùng source, binary và report của cùng revision.
- [ ] Scanner exit status được phân biệt với quality gate status.
- [ ] Upload accepted được phân biệt với server processing complete.
- [ ] CI chờ đúng analysis task và lấy kết quả gate cuối cùng.
- [ ] Gate condition, severity, measures và new code baseline được hiểu rõ.
- [ ] PR check gắn với commit SHA hiện tại, không dùng kết quả cũ.
- [ ] Build/test, scanner và quality gate được cấu hình thành các check phù hợp.
- [ ] Trạng thái pending, unknown, cancelled và thiếu dữ liệu không bị coi là pass.
- [ ] Chính sách fail-open/fail-closed và ngoại lệ được công bố.
- [ ] Log, task ID, commit và gate conditions được lưu đủ để điều tra.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Build success | Các bước build được cấu hình đã hoàn tất thành công |
| Scanner success | Scanner thực thi thành công theo chế độ và hợp đồng của công cụ |
| Upload accepted | Server đã tiếp nhận gói phân tích |
| Server processing complete | Máy chủ đã xử lý xong tác vụ phân tích |
| Quality gate passed | Kết quả đáp ứng các điều kiện quality gate |
| Quality gate failed | Một hoặc nhiều điều kiện gate không đạt |
| Pending/unknown | Chưa có kết quả cuối hoặc chưa xác định được trạng thái |
| Task ID | Mã định danh tác vụ phân tích trên server |
| Required status check | Trạng thái CI bắt buộc trước khi merge |
| Fail-open | Cho phép tiếp tục theo ngoại lệ khi không có kết quả kiểm tra |
| Fail-closed | Chặn merge khi thiếu kết quả kiểm tra bắt buộc |

Build thành công, scanner thành công và quality gate đạt là ba kết quả riêng. Build xác nhận khả năng build theo lệnh đã chạy; scanner xác nhận bước phân tích và gửi dữ liệu đã hoàn tất theo cấu hình; quality gate xác nhận kết quả đáp ứng chính sách chất lượng. Khi CI lưu đúng revision, chờ server xử lý đến trạng thái cuối và công bố từng check rõ ràng, nhóm có thể biết chính xác pipeline đang thành công ở đâu, thất bại ở đâu và cần hành động gì trước khi merge.
