# Kiến thức Git, build, kiểm thử và CI cần chuẩn bị

Đánh giá chất lượng mã liên tục chỉ hữu ích khi nó chạy trên đúng phiên bản mã nguồn, trong một môi trường build có thể tái lập và cùng với kết quả kiểm thử đáng tin cậy. Vì vậy, trước khi đưa rule, quality profile và quality gate vào commit, pull request (PR) hoặc CI, nhóm phát triển cần hiểu cách Git quản lý thay đổi, cách dự án được build, cách kiểm thử tạo bằng chứng và cách CI tự động thực hiện các bước đó.

Bài học này hệ thống hóa các kiến thức nền tảng cần có để tích hợp kiểm tra chất lượng mã vào quy trình phát triển. Các lệnh và cấu hình minh họa có thể cần điều chỉnh theo ngôn ngữ, framework và nền tảng CI của dự án.

## 1. Bức tranh tổng thể: từ thay đổi mã đến kết quả chất lượng

Một quy trình kiểm tra liên tục thường bắt đầu khi lập trình viên tạo commit hoặc mở/cập nhật PR. CI lấy đúng phiên bản mã nguồn, cài đặt dependency, build dự án, chạy kiểm thử, thu thập dữ liệu coverage và thực hiện phân tích chất lượng. Kết quả được trả về PR hoặc hệ thống quản lý mã nguồn để nhóm quyết định có thể merge hay cần sửa.

```mermaid
flowchart TD
    A[Thay đổi mã nguồn] --> B[Git commit và push]
    B --> C[Push hoặc mở/cập nhật PR]
    C --> D[CI checkout đúng revision]
    D --> E[Cài dependency và build]
    E --> F[Chạy kiểm thử và tạo báo cáo]
    F --> G[Phân tích mã theo rule/profile]
    G --> H[Đánh giá quality gate]
    H --> I[Trả trạng thái và báo cáo về PR]
    I --> J{Đạt điều kiện merge?}
    J -->|Có| K[Review và merge]
    J -->|Chưa| L[Phân loại cảnh báo, sửa và chạy lại]
    L --> B
```

Mỗi bước cung cấp một loại bằng chứng khác nhau:

- Git xác định chính xác thay đổi nào được kiểm tra và thay đổi đó thuộc commit/nhánh nào.
- Build xác nhận mã có thể được biên dịch, đóng gói hoặc chuẩn bị để chạy trong môi trường đã định.
- Kiểm thử cung cấp bằng chứng về hành vi của phần mềm; báo cáo coverage cho biết phần mã nào đã được thực thi trong các bài kiểm thử.
- Phân tích mã tìm các vấn đề có thể nhận diện bằng rule, đồng thời đo các chỉ số như duplication và complexity.
- Quality gate áp dụng các điều kiện đã thống nhất để kết luận kết quả có đạt yêu cầu chất lượng hay không.

Các bước phụ thuộc lẫn nhau. Ví dụ, phân tích coverage sẽ thiếu dữ liệu nếu kiểm thử không tạo báo cáo hoặc CI không chuyển báo cáo đến công cụ phân tích. Một kết quả phân tích cũng khó so sánh nếu CI kiểm tra nhầm nhánh hoặc dùng dependency khác với môi trường phát triển.

## 2. Kiến thức Git cần nắm

Git là hệ thống quản lý phiên bản phân tán. Git lưu lịch sử thay đổi dưới dạng các commit, cho phép nhiều người làm việc trên các nhánh riêng và kết hợp thay đổi có kiểm soát. Trong quy trình kiểm tra chất lượng, Git giúp xác định phạm vi mã mới, liên kết kết quả CI với commit và hỗ trợ truy vết nguyên nhân khi chất lượng thay đổi.

### 2.1. Working tree, staging area, commit và remote

- **Working tree** là các tệp đang có trong thư mục làm việc. Thay đổi ở đây chưa tự động trở thành một phần của commit.
- **Staging area** là vùng chọn những thay đổi sẽ được đưa vào commit tiếp theo.
- **Commit** là một điểm trong lịch sử, có mã định danh và thông điệp mô tả thay đổi.
- **Branch** là dòng phát triển có thể di chuyển đến các commit khác nhau. Nhánh giúp cô lập công việc trước khi tích hợp.
- **Remote** là kho Git ở nơi khác, thường dùng để chia sẻ nhánh và phối hợp qua PR.

Các lệnh thường dùng để kiểm tra trạng thái và chuẩn bị một commit:

```bash
git status
git diff
git diff --staged
git add src/example-file
git diff --staged
git commit -m "Add input validation"
git log --oneline -5
```

`git status` cho biết tệp nào đã thay đổi, được staging hay chưa được Git theo dõi. `git diff` xem khác biệt chưa staging; `git diff --staged` xem chính xác phần sẽ được commit. Nên xem lại diff trước khi commit để tránh đưa nhầm tệp sinh tự động, dữ liệu cục bộ hoặc thông tin bí mật vào lịch sử.

### 2.2. Nhánh, PR và phạm vi thay đổi

Một luồng làm việc phổ biến là tạo nhánh từ nhánh chính, thực hiện một nhóm thay đổi có mục tiêu, push nhánh và mở PR. PR giúp người khác review diff và cung cấp điểm kích hoạt cho CI. Khi PR được cập nhật, CI thường chạy lại trên revision mới nhất của nhánh.

```bash
git switch main
git pull --ff-only
git switch -c feature/validate-input
# chỉnh sửa mã và kiểm tra cục bộ
git status
git diff
git add src/example-file
git commit -m "Validate incoming input"
git push -u origin feature/validate-input
```

Tên nhánh và thông điệp commit nên giúp người đọc hiểu mục tiêu thay đổi. Một commit nhỏ, tập trung thường dễ review và dễ xác định commit gây ra lỗi hơn một commit chứa nhiều thay đổi không liên quan.

Khi tích hợp nhánh, nhóm có thể dùng merge hoặc rebase tùy quy ước dự án. Merge ghi nhận việc kết hợp các dòng lịch sử; rebase đặt lại các commit của nhánh lên một nền lịch sử khác. Rebase có thể viết lại mã định danh commit, vì vậy cần tuân thủ quy ước nhóm và thận trọng với nhánh đã được người khác sử dụng. Không tự ý force-push lên nhánh dùng chung.

### 2.3. Git và phân tích mã mới

Nhiều quy trình chất lượng đánh giá riêng phần **mã mới** được thêm hoặc sửa trong một khoảng thời gian hay so với một nhánh nền. Cách này giúp nhóm tập trung ngăn vấn đề mới xuất hiện trong khi vẫn xử lý dần các vấn đề tồn tại từ trước.

Để phép so sánh có ý nghĩa, cần:

1. Xác định nhánh chính hoặc revision nền mà công cụ phân tích sẽ so sánh.
2. Bảo đảm CI checkout đúng commit của PR và có đủ thông tin Git cần thiết.
3. Tránh cấu hình nhánh nền không tồn tại hoặc khác tên giữa máy phát triển và CI.
4. Giữ lịch sử và thông tin revision nhất quán khi chạy phân tích.

Nếu CI chỉ checkout một phần lịch sử (shallow clone), một số công cụ có thể thiếu dữ liệu để xác định mã mới hoặc liên kết blame. Khi đó cần điều chỉnh độ sâu checkout theo yêu cầu của công cụ và nền tảng CI.

### 2.4. Tệp cấu hình và dữ liệu không nên commit

`.gitignore` quy định các tệp Git bỏ qua, chẳng hạn thư mục build, cache hoặc tệp môi trường cục bộ. Tuy nhiên, `.gitignore` không tự xóa các tệp đã được theo dõi trước đó. Các tệp lock dependency và cấu hình build thường cần được commit để mọi môi trường cài cùng phiên bản thư viện. Ngược lại, token, mật khẩu, khóa riêng và dữ liệu nhạy cảm không được đưa vào repository; hãy dùng kho secrets của CI.

## 3. Kiến thức build cần nắm

Build là quá trình biến mã nguồn và dependency thành đầu ra mà dự án có thể kiểm tra hoặc triển khai. Tùy hệ sinh thái, build có thể gồm biên dịch, kiểm tra kiểu, đóng gói, tạo bundle, sinh mã và chạy các bước xác minh.

### 3.1. Build khác với kiểm thử và phân tích mã

Các bước này có liên quan nhưng trả lời những câu hỏi khác nhau:

| Hoạt động | Câu hỏi chính | Ví dụ đầu ra |
|---|---|---|
| Build | Mã có biên dịch/đóng gói được trong môi trường này không? | Binary, package, bundle hoặc build report |
| Kiểm thử | Hành vi có đúng với các trường hợp đã định nghĩa không? | Test report, log, kết quả pass/fail |
| Phân tích tĩnh | Mã có vi phạm rule hoặc có dấu hiệu rủi ro không? | Danh sách issue và chỉ số chất lượng |
| Quality gate | Kết quả có đáp ứng chính sách chất lượng đã thống nhất không? | Trạng thái pass/fail và điều kiện chưa đạt |

Một dự án có thể build thành công nhưng vẫn có lỗi logic; tất cả test có thể pass nhưng mã vẫn có độ phức tạp cao hoặc chứa vấn đề bảo trì. Vì vậy, không nên xem build thành công là bằng chứng duy nhất về chất lượng.

### 3.2. Dependency và môi trường build

Build phụ thuộc vào runtime, compiler, SDK, công cụ build và thư viện bên ngoài. Hai máy dùng phiên bản dependency hoặc runtime khác nhau có thể tạo kết quả khác nhau. Để tăng tính nhất quán:

- Khai báo rõ phiên bản runtime và công cụ build được hỗ trợ.
- Dùng lockfile hoặc cơ chế khóa phiên bản tương đương khi hệ sinh thái hỗ trợ.
- Ưu tiên wrapper của dự án, ví dụ Maven Wrapper hoặc Gradle Wrapper, để dùng phiên bản build tool đã quy định.
- Quản lý biến môi trường và cấu hình theo từng môi trường; không dựa vào thiết lập ngầm trên máy cá nhân.
- Dùng cùng quy trình cài dependency trong máy phát triển và CI khi có thể.

Build có thể không tái lập nếu phụ thuộc vào thư viện không khóa phiên bản, thời gian hệ thống, tệp cục bộ không được commit, dịch vụ ngoài hoặc thứ tự thực thi không ổn định. Khi gặp lỗi chỉ xuất hiện trên CI, cần so sánh runtime, biến môi trường, dependency, quyền truy cập và lệnh thực tế mà CI chạy.

### 3.3. Lệnh build và mã thoát

Mỗi repository nên có lệnh chuẩn để build và xác minh. Ví dụ dưới đây chỉ mang tính minh họa theo từng hệ sinh thái:

```bash
# Java với Maven Wrapper
./mvnw clean verify

# Java với Gradle Wrapper
./gradlew clean check

# Node.js
npm ci
npm test

# Python
python -m pytest
```

Trên Windows, wrapper của Maven thường được gọi bằng `mvnw.cmd`, còn Gradle bằng `gradlew.bat`. Hãy dùng đúng lệnh được repository quy định thay vì sao chép máy móc ví dụ trên.

CI thường dựa vào **mã thoát** của tiến trình để xác định một bước thành công hay thất bại. Mã thoát khác `0` thường biểu thị lỗi. Một script không được nuốt lỗi hoặc luôn trả về `0`, vì điều đó có thể khiến pipeline báo xanh dù build hay test đã thất bại.

### 3.4. Artifact, cache và tính tái lập

Artifact là đầu ra được tạo trong quá trình build hoặc kiểm thử, ví dụ package, binary, báo cáo test hay báo cáo coverage. Artifact giúp lưu bằng chứng, phục vụ bước sau và hỗ trợ điều tra lỗi. Nên đặt tên hoặc gắn metadata để biết artifact thuộc commit, nhánh và lần chạy nào.

Cache dependency có thể giảm thời gian CI, nhưng cache chỉ là tối ưu hiệu năng. Khóa cache nên phản ánh các yếu tố ảnh hưởng đến dependency, chẳng hạn lockfile và phiên bản runtime. Khi nghi ngờ cache cũ gây lỗi, cần có cách chạy lại với cache sạch để kiểm chứng.

## 4. Kiến thức kiểm thử cần nắm

Kiểm thử xác minh hành vi phần mềm bằng cách chạy mã với đầu vào và điều kiện xác định. Kết quả kiểm thử là một phần bằng chứng quan trọng cho quy trình kiểm tra chất lượng liên tục.

### 4.1. Các cấp độ kiểm thử

- **Unit test** kiểm tra một hàm, lớp hoặc đơn vị nhỏ trong phạm vi cô lập. Unit test thường chạy nhanh và giúp khoanh vùng lỗi tốt.
- **Integration test** kiểm tra sự phối hợp giữa nhiều thành phần, ví dụ mã ứng dụng với cơ sở dữ liệu hoặc API khác.
- **End-to-end (E2E) test** kiểm tra luồng sử dụng xuyên suốt qua các thành phần gần với cách người dùng tương tác. Loại này thường tốn thời gian và phụ thuộc môi trường nhiều hơn.
- **Regression test** kiểm tra lại hành vi đã có để phát hiện lỗi phát sinh sau thay đổi. Đây là mục tiêu có thể được thực hiện ở nhiều cấp độ test khác nhau.

Không có một tỷ lệ cố định phù hợp cho mọi dự án. Nhóm nên ưu tiên test nhanh và ổn định cho mỗi commit/PR, sau đó chạy các kiểm thử tích hợp hoặc E2E phù hợp với chi phí và rủi ro.

### 4.2. Coverage cho biết điều gì?

Coverage là số đo mức độ mã được thực thi khi chạy một tập kiểm thử. Tùy công cụ, báo cáo có thể thể hiện line coverage, statement coverage, branch coverage hoặc các loại coverage khác. Ví dụ, line coverage 80% nghĩa là 80% số dòng được công cụ tính vào mẫu đo đã được thực thi trong lần chạy đó.

Coverage giúp nhận diện vùng mã chưa được kiểm thử, nhưng không chứng minh rằng các assertion có ý nghĩa hoặc mọi trường hợp biên đã được kiểm tra. Một test có thể chạy qua một dòng mã mà không xác minh kết quả đúng. Vì vậy, cần xem coverage cùng với chất lượng trường hợp kiểm thử, mức độ rủi ro và thay đổi thực tế.

Để coverage được dùng trong phân tích liên tục:

1. Cấu hình công cụ test tạo báo cáo coverage ở định dạng mà công cụ phân tích hỗ trợ.
2. Đảm bảo test thực sự chạy trước bước phân tích.
3. Cấu hình đúng đường dẫn báo cáo trong CI và xác minh tệp tồn tại.
4. Đảm bảo đường dẫn source/test được ánh xạ đúng, đặc biệt khi build trong container hoặc thư mục làm việc khác.
5. Kiểm tra báo cáo thuộc cùng commit với mã được phân tích.

Nếu báo cáo không được tạo hoặc không được tìm thấy, công cụ có thể hiển thị coverage bằng 0 hoặc không có dữ liệu. Cần phân biệt tình trạng thiếu dữ liệu với kết quả coverage thấp thực sự.

### 4.3. Test ổn định và có thể lặp lại

Một test ổn định cho kết quả nhất quán khi chạy lại trong cùng điều kiện. Test chập chờn (flaky test) lúc pass, lúc fail dù mã không đổi sẽ làm giảm niềm tin vào CI và khiến nhóm khó nhận ra lỗi thật.

Các nguyên nhân phổ biến gồm phụ thuộc thứ tự test, dùng chung dữ liệu, thời gian chờ cố định, phụ thuộc mạng hoặc dịch vụ ngoài, rò rỉ trạng thái giữa các test và khác biệt múi giờ/locale. Cách xử lý nên bắt đầu bằng việc làm rõ điều kiện, cô lập dữ liệu, kiểm soát đồng hồ và thay thế phụ thuộc ngoài bằng mock/fake khi phù hợp. Không nên lặp lại test thất bại vô hạn hoặc bỏ qua lỗi chỉ để pipeline chuyển sang màu xanh.

Test cũng cần có assertion kiểm tra kết quả có ý nghĩa. Tên test nên mô tả hành vi hoặc điều kiện; dữ liệu đầu vào nên giúp người đọc hiểu tình huống đang được xác minh. Khi sửa lỗi, hãy bổ sung test tái hiện lỗi nếu có thể để ngăn lỗi quay lại.

## 5. Kiến thức CI cần nắm

Continuous Integration (CI) là thực hành tích hợp thay đổi thường xuyên và tự động xác minh chúng bằng một quy trình dùng chung. Nền tảng CI thường cung cấp runner, trigger, job, step, log, artifact, secrets và trạng thái chạy.

### 5.1. Trigger, runner, job và step

- **Trigger** xác định sự kiện khởi chạy pipeline, thường là push, mở PR, cập nhật PR hoặc chạy theo lịch.
- **Runner** là môi trường thực thi job, có thể là máy ảo do nền tảng quản lý hoặc máy do tổ chức tự vận hành.
- **Job** là nhóm công việc chạy trên runner; các job có thể phụ thuộc hoặc chạy song song.
- **Step** là một hành động hoặc lệnh trong job, ví dụ checkout mã, cài dependency, build hoặc chạy test.
- **Artifact** lưu đầu ra của job; **log** ghi lại lệnh và thông tin thực thi để điều tra.
- **Secret** lưu thông tin xác thực cần thiết cho job, chẳng hạn token truy cập dịch vụ phân tích.

Pipeline cần chạy trên đúng revision. Với PR, nền tảng có thể tạo merge commit tạm thời hoặc checkout head commit tùy cấu hình. Hãy hiểu hành vi của nền tảng để biết kết quả đang phản ánh mã nào.

### 5.2. Thứ tự các bước trong pipeline

Một pipeline cơ bản cho kiểm tra chất lượng có thể được mô tả như sau:

```yaml
pipeline:
  triggers:
    - push
    - pull_request
  jobs:
    verify:
      steps:
        - checkout-source
        - setup-runtime-and-build-tools
        - install-locked-dependencies
        - build-project
        - run-tests-and-export-coverage
        - publish-test-and-coverage-reports
        - run-static-code-analysis
        - evaluate-quality-gate
```

Đây là cấu trúc khái niệm, không phải tệp cấu hình có thể chạy trực tiếp trên một nền tảng CI cụ thể. Khi triển khai, cần chuyển từng bước sang cú pháp của nền tảng đang dùng và kiểm tra phiên bản action/plugin tương ứng.

Thứ tự này giúp bước phân tích nhận được mã đã checkout, dependency phù hợp và báo cáo kiểm thử mới nhất. Nếu dự án có nhiều job, hãy bảo đảm job phân tích nhận được artifact báo cáo từ job test và cả hai cùng thuộc một revision.

### 5.3. CI status và điều kiện merge

Pipeline thường trả về trạng thái như success, failure, cancelled hoặc skipped. Repository có thể cấu hình các status check bắt buộc để PR chỉ được merge khi những job quan trọng đã hoàn thành thành công và các yêu cầu review được đáp ứng.

Quality gate là chính sách chất lượng do nhóm định nghĩa. Gate có thể xem xét các điều kiện như coverage trên mã mới, duplication, độ phức tạp hoặc issue theo mức độ nghiêm trọng. CI cần chờ kết quả gate và trả trạng thái rõ ràng về PR. Nếu pipeline chỉ khởi chạy phân tích nhưng không chờ hoặc không đọc kết quả gate, người review có thể hiểu nhầm rằng PR đã được kiểm tra đầy đủ.

Không nên đặt mọi job thành điều kiện merge bắt buộc một cách thiếu cân nhắc. Hãy xác định check nào bảo vệ nhánh chính, check nào chỉ cung cấp thông tin, và cách xử lý khi dịch vụ ngoài tạm thời không khả dụng. Quy tắc phải được truyền đạt rõ để người phát triển biết cần khắc phục điều gì.

### 5.4. Bảo mật và độ tin cậy của pipeline

Token dùng cho dịch vụ phân tích nên được lưu trong secrets của nền tảng CI và chỉ cấp cho job cần sử dụng. Không ghi token vào log, mã nguồn, tham số dòng lệnh dễ bị lưu lại hoặc artifact công khai. Cấp quyền tối thiểu cho token và luân chuyển khi nghi ngờ bị lộ.

Với pipeline chạy trên mã từ fork hoặc nguồn không đáng tin cậy, cần hiểu chính sách cấp secrets của nền tảng trước khi cho phép job truy cập. Giới hạn quyền ghi repository, kiểm soát script được thực thi và cố định phiên bản action/plugin giúp giảm rủi ro từ thay đổi ngoài dự kiến.

## 6. Liên hệ Git, build, test và CI với kiểm tra chất lượng mã

Kiểm tra chất lượng liên tục thường kết hợp rule, quality profile, quality gate và các chỉ số. Các khái niệm này có vai trò khác nhau:

- **Rule** mô tả một điều kiện hoặc mẫu mã cần phát hiện, chẳng hạn cách dùng API không an toàn, lỗi tiềm ẩn hoặc cấu trúc khó bảo trì.
- **Quality profile** là tập rule được chọn và cấu hình cho một ngôn ngữ hoặc phạm vi mã.
- **Quality gate** là tập điều kiện đánh giá kết quả phân tích, từ đó quyết định đạt hay không đạt.
- **Coverage** phản ánh mức mã được thực thi bởi test; **duplication** phản ánh phần mã trùng lặp theo cách công cụ xác định; **complexity** phản ánh độ phức tạp của cấu trúc điều khiển hoặc mã theo thước đo cụ thể.

Các chỉ số là tín hiệu để điều tra và cải tiến, không phải kết luận đầy đủ về chất lượng thiết kế. Complexity cao có thể chỉ ra một hàm khó hiểu hoặc khó kiểm thử, nhưng cần xem ngữ cảnh trước khi quyết định tách hàm hay thay đổi thiết kế. Duplication có thể làm tăng chi phí bảo trì, nhưng một số đoạn lặp có chủ đích có thể dễ hiểu hơn một abstraction quá phức tạp. Coverage thấp chỉ ra vùng chưa được thực thi, nhưng coverage cao vẫn có thể đi kèm test yếu.

### 6.1. Phân biệt mã mới và toàn bộ mã nguồn

Trong một repository lâu năm, có thể tồn tại nhiều issue cũ. Nếu mỗi PR đều bị chặn bởi toàn bộ vấn đề lịch sử, nhóm có thể khó cải thiện từng bước. Một cách tiếp cận phổ biến là đặt điều kiện nghiêm ngặt cho mã mới, đồng thời theo dõi nợ chất lượng trên toàn bộ mã nguồn theo kế hoạch riêng.

Để làm được điều này, cấu hình phân tích cần xác định chính xác nhánh nền và khoảng mã mới. Kết quả phải gắn với đúng commit. Nếu nhánh nền sai hoặc lịch sử Git không đầy đủ, số liệu mã mới có thể không chính xác.

### 6.2. Phân loại cảnh báo và xử lý

Khi nhận cảnh báo từ phân tích, hãy đọc vị trí mã, rule, mức độ, luồng dữ liệu liên quan và điều kiện kích hoạt. Sau đó phân loại:

| Loại kết quả | Cách xử lý phù hợp |
|---|---|
| Vấn đề có thật và thuộc phạm vi thay đổi | Sửa mã và bổ sung/điều chỉnh test nếu cần |
| Vấn đề có thật nhưng nằm ngoài phạm vi PR | Ghi nhận, tạo công việc theo dõi và đánh giá mức độ ưu tiên |
| Cảnh báo sai do giới hạn phân tích hoặc thiếu ngữ cảnh | Xác minh bằng bằng chứng; chỉ đánh dấu false positive theo quy trình nhóm |
| Rủi ro được chấp nhận có chủ đích | Ghi lý do, phạm vi và người/quy trình chấp thuận theo chính sách dự án |
| Cảnh báo không còn phù hợp sau khi mã thay đổi | Chạy phân tích lại để xác nhận trạng thái mới |

Không nên tắt rule hàng loạt hoặc đánh dấu false positive chỉ để làm quality gate đạt. Mỗi ngoại lệ nên có lý do có thể kiểm tra lại. Với issue nghiêm trọng, cần ưu tiên đánh giá tác động và khả năng khai thác trước khi quyết định thời điểm sửa.

## 7. Quy trình thực hành cho một PR

Giả sử một lập trình viên thay đổi chức năng xác thực dữ liệu đầu vào. Có thể áp dụng quy trình sau:

1. **Cập nhật nhánh nền và tạo nhánh công việc.** Xác nhận đang ở đúng repository, đúng nhánh và working tree không chứa thay đổi ngoài ý muốn.
2. **Thực hiện thay đổi nhỏ, có mục tiêu.** Viết hoặc cập nhật test cho đầu vào hợp lệ, không hợp lệ và các trường hợp biên quan trọng.
3. **Build và test cục bộ.** Dùng lệnh chuẩn của repository; kiểm tra mã thoát và đọc báo cáo khi có lỗi.
4. **Xem lại diff.** Xác nhận chỉ có tệp cần thiết, không đưa secret, artifact hoặc tệp môi trường cá nhân vào commit.
5. **Commit và push.** Viết thông điệp mô tả thay đổi, sau đó mở hoặc cập nhật PR.
6. **Đọc kết quả CI.** Kiểm tra revision được chạy, build/test status, log và việc tạo báo cáo coverage.
7. **Đọc kết quả phân tích.** Xem issue mới, coverage, duplication, complexity và trạng thái quality gate. Phân loại cảnh báo theo bằng chứng.
8. **Sửa và chạy lại.** Nếu có lỗi, cập nhật mã hoặc cấu hình, push commit mới và xác minh CI đã chạy trên revision mới nhất.
9. **Review và merge.** Chỉ merge khi các kiểm tra bắt buộc và quy trình review của repository đã hoàn tất.

Khi CI thất bại, nên xác định bước thất bại đầu tiên và đọc log của bước đó. Ví dụ: lỗi checkout thường liên quan quyền hoặc ref; lỗi dependency có thể do mạng, registry hoặc lockfile; lỗi test có thể là lỗi chức năng hay test chập chờn; thiếu coverage report thường liên quan cấu hình đường dẫn hoặc bước export; quality gate fail cần đọc điều kiện cụ thể chưa đạt. Việc phân loại theo bước giúp tránh sửa nhầm mã khi nguyên nhân thực tế nằm ở môi trường hoặc cấu hình pipeline.

## 8. Checklist kiến thức và cấu hình cần chuẩn bị

Trước khi tích hợp kiểm tra chất lượng vào commit, PR và CI, nhóm nên xác nhận:

- [ ] Thành viên biết xem `git status`, `git diff`, staging area, commit và lịch sử nhánh.
- [ ] Repository có quy ước branch/PR và xác định được nhánh nền dùng cho phân tích mã mới.
- [ ] `.gitignore` loại bỏ đúng tệp sinh tự động; lockfile và cấu hình build cần thiết được quản lý trong Git.
- [ ] Phiên bản runtime, SDK, compiler và build tool được xác định rõ.
- [ ] Có lệnh build chuẩn có thể chạy trên máy phát triển và CI.
- [ ] Có lệnh test chuẩn, test có assertion hữu ích và dữ liệu kiểm thử được kiểm soát.
- [ ] Báo cáo test và coverage được tạo ở định dạng được công cụ phân tích hỗ trợ.
- [ ] Nhóm hiểu giới hạn của coverage, duplication và complexity; không dùng một chỉ số riêng lẻ để kết luận chất lượng.
- [ ] Pipeline chạy trên đúng revision và có log/artifact đủ để điều tra.
- [ ] Secrets được lưu và cấp quyền phù hợp; không xuất hiện trong repository hoặc log.
- [ ] Quality profile và quality gate có chủ sở hữu, phạm vi và điều kiện được giải thích rõ.
- [ ] Có quy trình phân loại issue, xử lý false positive và ghi nhận ngoại lệ có lý do.
- [ ] Các status check cần thiết được cấu hình rõ trong quy tắc bảo vệ nhánh.

## 9. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn gọn |
|---|---|
| Repository | Kho lưu mã nguồn và lịch sử phiên bản |
| Commit | Điểm lưu thay đổi trong lịch sử Git |
| Branch | Nhánh phát triển độc lập |
| Pull request | Yêu cầu review và tích hợp thay đổi vào nhánh đích |
| Build | Quá trình biên dịch/đóng gói hoặc chuẩn bị đầu ra của dự án |
| Dependency | Thư viện hoặc thành phần mà dự án cần để build/chạy |
| Artifact | Tệp đầu ra được lưu từ một bước hoặc lần chạy CI |
| Unit/Integration/E2E test | Các cấp độ kiểm thử từ đơn vị đến luồng xuyên suốt |
| Coverage | Chỉ số về phần mã được thực thi khi chạy test |
| CI | Quy trình tích hợp và xác minh thay đổi tự động |
| Rule | Điều kiện phân tích dùng để phát hiện một loại vấn đề |
| Quality profile | Tập rule được áp dụng cho phạm vi mã/ngôn ngữ |
| Quality gate | Các điều kiện quyết định kết quả chất lượng đạt hay không |
| Flaky test | Test có kết quả không ổn định giữa các lần chạy tương đương |

Khi Git cung cấp đúng revision, build tạo được môi trường và artifact nhất quán, test tạo bằng chứng đáng tin cậy, và CI thực thi các bước theo cùng một quy trình, kết quả phân tích chất lượng mới có thể được dùng để đưa ra quyết định trong PR. Đây là nền tảng để nhóm áp dụng rule và quality profile một cách nhất quán, theo dõi coverage, duplication, complexity và dùng quality gate để ngăn chất lượng mã mới suy giảm theo thời gian.
