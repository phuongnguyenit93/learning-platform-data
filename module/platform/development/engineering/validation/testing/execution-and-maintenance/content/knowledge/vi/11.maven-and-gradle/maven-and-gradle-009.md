# Phân biệt kết quả tái sử dụng từ cache với test thực sự chạy lại

Khi một lệnh Maven hoặc Gradle kết thúc nhanh và hiển thị trạng thái thành công, điều đó chưa đủ để kết luận các test đã được thực thi trong lần chạy hiện tại. Build tool có thể giữ nguyên output vì task không thay đổi, khôi phục output từ build cache, bỏ qua task theo cấu hình hoặc chỉ biên dịch lại phần cần thiết. Những cơ chế này giúp tiết kiệm thời gian, nhưng cần được phân biệt với việc test method thực sự chạy lại.

Trong vận hành kiểm thử, báo cáo phải cho biết lần chạy hiện tại đã thực thi test nào, kết quả nào được tái sử dụng, test nào bị bỏ qua và bằng chứng nào chứng minh điều đó. Nếu không phân biệt, nhóm có thể báo PASS dựa trên report cũ, bỏ qua lỗi chỉ xuất hiện trong môi trường hiện tại hoặc đánh giá sai hiệu quả của pipeline.

Bài này tập trung vào Maven và Gradle: cách hai build tool xử lý task và test, dấu hiệu nhận biết cache hit hoặc task skip, cách buộc test thực thi lại, cách đọc report và cách thiết kế CI/CD để kết quả có thể truy vết.

## 1. Phân biệt build thành công và test thực sự chạy

Một lệnh build có thể thành công dù không có test method nào chạy trong lần hiện tại. Cần phân biệt các khái niệm:

- **Build success:** các phase hoặc task được yêu cầu kết thúc mà không có lỗi khiến build thất bại.
- **Test execution:** test runner thực sự khởi chạy và thực thi test method hoặc invocation.
- **Up-to-date:** build tool xác định output hiện tại vẫn hợp lệ theo input đã khai báo nên không thực thi lại task.
- **Build cache hit:** build tool khôi phục output đã lưu từ lần chạy trước thay vì thực thi task hiện tại.
- **Skipped:** task hoặc test bị bỏ qua do cấu hình, điều kiện, filter hoặc annotation.
- **No tests discovered:** runner không tìm thấy test phù hợp với phạm vi được chọn.
- **Dependency cache hit:** build tool dùng lại thư viện đã tải hoặc artifact dependency; điều này tự nó không có nghĩa test result được cache.

Một build có thể vừa dùng dependency cache, vừa biên dịch một số source, vừa thực thi test. Không nên gộp tất cả cơ chế tái sử dụng thành một trạng thái chung là “test cache”.

## 2. Các loại cache và trạng thái thường gặp

| Cơ chế | Tái sử dụng điều gì? | Test có chạy trong lần hiện tại? |
|---|---|---|
| Dependency cache | JAR, plugin, package hoặc metadata dependency | Có thể có; cache dependency không quyết định việc chạy test |
| Incremental compilation | Output biên dịch khi source không đổi | Test vẫn có thể chạy |
| Up-to-date check | Output của task nếu input và output không đổi | Không chạy task đó |
| Build cache | Output task được lưu từ lần chạy trước | Không thực thi task nếu output được khôi phục |
| Task/test skip | Task hoặc test được loại theo cấu hình | Không chạy phần bị skip |
| Test rerun | Thực thi lại test đã chọn | Có chạy lại, có thể nhiều attempt |

Điểm cần xác minh là trạng thái của **task test** và trạng thái của **từng test case**. Một task có thể được thực thi nhưng một số test bị disabled, aborted hoặc không khớp selector. Ngược lại, report có thể tồn tại dù task không chạy trong lần hiện tại.

## 3. Gradle: up-to-date check

Gradle theo dõi input và output của task. Nếu task đã chạy trước đó, output vẫn tồn tại và Gradle xác định các input không thay đổi, task có thể được đánh dấu `UP-TO-DATE`. Khi đó Gradle không thực thi action của task trong lần build hiện tại.

Ví dụ output trên console:

~~~text
> Task :compileJava UP-TO-DATE
> Task :test UP-TO-DATE
~~~

`UP-TO-DATE` cho biết Gradle đã bỏ qua việc thực thi task vì kết quả trước đó vẫn được xem là hợp lệ. Đây không phải bằng chứng rằng test vừa chạy và pass trong lần hiện tại.

Up-to-date check chỉ đáng tin khi task khai báo đầy đủ input và output. Nếu test phụ thuộc vào trạng thái ngoài build graph như dữ liệu database, cấu hình service, feature flag hoặc trạng thái sandbox mà không được khai báo là input, Gradle có thể đánh giá task là up-to-date dù điều kiện thực tế đã thay đổi.

### 3.1. Vì sao input/output khai báo quan trọng?

Ví dụ test phụ thuộc vào dataset version và endpoint môi trường. Nếu các giá trị này ảnh hưởng kết quả nhưng không nằm trong input của task, Gradle có thể không nhận ra chúng đã đổi.

Cần khai báo các thuộc tính có ảnh hưởng đến kết quả:

~~~kotlin
tasks.test {
    inputs.property("testDatasetVersion", providers.gradleProperty("testDatasetVersion"))
    inputs.property("testEnvironment", providers.gradleProperty("testEnvironment"))
}
~~~

Đoạn cấu hình minh họa cách đưa tham số vào input của task. Trong dự án thực tế, cần cung cấp giá trị ổn định, không chứa secret và xác minh provider có giá trị đúng trong CI. Nếu test phụ thuộc vào trạng thái mutable bên ngoài không thể mô tả đầy đủ, cân nhắc không dùng up-to-date result cho task đó.

## 4. Gradle: build cache

Gradle build cache lưu output của task theo khóa được tính từ input đã khai báo. Khi một task cacheable có cùng input với lần chạy trước và cache entry tồn tại, Gradle có thể khôi phục output từ local hoặc remote build cache.

Console có thể hiển thị:

~~~text
> Task :test FROM-CACHE
~~~

`FROM-CACHE` có nghĩa output của task được lấy từ build cache. Task không thực thi test method trên worker hiện tại trong lần build đó. Output được khôi phục có thể bao gồm report và file kết quả của lần chạy đã tạo cache entry.

Không phải mọi task đều tự động phù hợp để cache. Test có side effect, phụ thuộc dịch vụ ngoài hoặc thay đổi dữ liệu dùng chung cần được đánh giá cẩn thận. Chỉ bật caching cho test task khi input/output được khai báo đầy đủ, test có thể tái lập và việc khôi phục output là đúng với mục đích pipeline. Cấu hình cacheability có thể khác theo task type, plugin và phiên bản Gradle.

### 4.1. Local và remote build cache

- **Local build cache:** lưu output trên máy hoặc worker hiện tại; có thể tăng tốc những lần build tiếp theo trên cùng môi trường.
- **Remote build cache:** cho phép các worker hoặc máy khác dùng lại output đã được lưu ở cache server.
- **Cache miss:** không có entry phù hợp; task có thể được thực thi nếu không bị up-to-date hoặc skip.
- **Cache disabled:** Gradle không đọc hoặc ghi build cache trong lần chạy theo cấu hình hiện tại.

Remote cache đặc biệt hữu ích trong CI, nhưng cần chính sách ghi/đọc rõ ràng. Không để một job không đáng tin cậy ghi output có thể được job phát hành sử dụng mà không có kiểm soát. Với test phụ thuộc môi trường, key cache cần phản ánh những yếu tố quyết định kết quả.

## 5. Nhận biết trạng thái task Gradle

Các trạng thái thường thấy trên console:

| Dấu hiệu | Ý nghĩa | Test có thực thi trong lần hiện tại? |
|---|---|---|
| Không có hậu tố như UP-TO-DATE | Task thường đã được thực thi | Có thể có; kiểm tra report và test events |
| UP-TO-DATE | Output cũ được xem là hợp lệ | Không |
| FROM-CACHE | Output được khôi phục từ build cache | Không |
| SKIPPED | Task bị bỏ qua do điều kiện hoặc cấu hình | Không |
| NO-SOURCE | Không có source đầu vào phù hợp | Không có test source được chạy bởi task đó |
| FAILED | Task thực thi và gặp lỗi | Có thể đã chạy một phần; kiểm tra report |
| Task không xuất hiện | Task không nằm trong execution graph hoặc không được gọi | Không có bằng chứng task chạy |

Khi task được thực thi, Gradle console thường hiển thị tên task mà không có hậu tố cache/skip. Tuy nhiên, điều này vẫn chưa chứng minh mọi test case đã chạy: task có thể discovery zero tests, filter loại hết test hoặc các test bị disabled.

Luôn kết hợp task outcome với test report, số lượng test được discovery và thời gian thực thi.

## 6. Gradle: buộc thực thi task test lại

Để bỏ qua up-to-date check và không dùng output từ build cache, có thể chạy:

~~~bash
./gradlew test --rerun-tasks --no-build-cache --info
~~~

Chọn một test cụ thể:

~~~bash
./gradlew test \
  --tests "com.acme.orders.OrderApiTest.createsOrder" \
  --rerun-tasks \
  --no-build-cache \
  --info
~~~

Ý nghĩa:

- `--rerun-tasks` yêu cầu Gradle thực thi lại các task trong execution graph, bỏ qua kết quả up-to-date.
- `--no-build-cache` tắt việc đọc/ghi build cache trong lần chạy này.
- `--info` tăng mức log để xem lý do task được thực thi hoặc bị bỏ qua.

Lệnh có thể khiến các task phụ thuộc trong graph cũng chạy lại, không chỉ riêng test. Với pipeline lớn, cần cân nhắc thời gian và chọn đúng task. Task vẫn có thể bị skip bởi điều kiện riêng như `onlyIf`, không có source hoặc cấu hình skip của test runner; các điều kiện đó cần kiểm tra riêng.

Không dùng mỗi `clean` để chứng minh test đã thực thi. Xóa output cục bộ có thể làm task không còn up-to-date, nhưng nếu task cacheable và build cache còn bật, Gradle vẫn có thể khôi phục output từ cache. Hãy kiểm tra outcome hoặc dùng cả hai tùy chọn buộc chạy lại ở trên.

## 7. Gradle: chạy test theo task và filter

Gradle thường tách unit test và integration test thành các task hoặc source set khác nhau. Cần gọi đúng task để không nhầm việc task test thành công với việc toàn bộ loại test đã được thực hiện.

Ví dụ chạy một method trong unit test:

~~~bash
./gradlew test --tests "com.acme.orders.OrderApiTest.createsOrder"
~~~

Chạy một class trong integration test:

~~~bash
./gradlew integrationTest --tests "com.acme.orders.OrderApiIT"
~~~

Chạy cả hai task và buộc thực thi:

~~~bash
./gradlew test integrationTest --rerun-tasks --no-build-cache --info
~~~

Tên `integrationTest` là ví dụ; dự án cần khai báo task tương ứng. Nếu filter không khớp test nào, task vẫn có thể kết thúc mà không có test method được thực thi tùy cấu hình. Kiểm tra report và số lượng test, đồng thời cấu hình để pipeline báo lỗi khi số test bằng zero ngoài chủ đích.

## 8. Gradle: các cơ chế cache khác không phải test result cache

Gradle còn có các cơ chế tái sử dụng khác:

- **Dependency cache:** dùng lại metadata và artifact dependency đã tải.
- **Configuration cache:** lưu kết quả cấu hình build để giảm thời gian configuration phase.
- **Incremental compilation:** chỉ biên dịch phần source bị ảnh hưởng.
- **Up-to-date check:** bỏ qua task khi output hợp lệ.
- **Build cache:** khôi phục output task từ cache.

`--no-configuration-cache` tắt configuration cache, nhưng tự nó không buộc test chạy lại. `--refresh-dependencies` yêu cầu làm mới kiểm tra dependency theo quy tắc của Gradle, không phải lệnh rerun test. Không dùng các tùy chọn này thay cho `--rerun-tasks` và `--no-build-cache` khi mục tiêu là xác minh test thực thi mới.

## 9. Maven: vòng đời build và test execution

Maven điều phối build qua lifecycle và plugin goal. Trong một dự án Java thông thường, Maven Surefire Plugin gắn với phase `test` để thực thi unit test. Khi gọi:

~~~bash
mvn test
~~~

Maven chạy các phase trước đó trong default lifecycle và gọi Surefire theo cấu hình dự án. Nếu không có cấu hình skip hoặc filter loại test, Surefire sẽ khám phá và thực thi test phù hợp.

Maven có thể báo source không cần biên dịch lại, ví dụ:

~~~text
Nothing to compile - all classes are up to date
~~~

Điều này nói về bước biên dịch. Nó không đồng nghĩa Surefire đã dùng test result cache. Trong cấu hình Maven thông thường, Surefire vẫn có thể chạy test sau khi compiler xác định không có source cần biên dịch.

### 9.1. Surefire và Failsafe

- **Surefire:** thường chạy unit test trong phase `test`.
- **Failsafe:** thường chạy integration test ở các phase `integration-test` và `verify`.

Ví dụ:

~~~bash
mvn test
~~~

chạy lifecycle đến phase test, còn:

~~~bash
mvn verify
~~~

chạy các phase trước đó, bao gồm integration-test và verify nếu Failsafe được cấu hình đúng.

Không giả định `mvn test` đã chạy integration test. Kiểm tra plugin binding, profile, include/exclude pattern và report của từng plugin.

## 10. Maven: nhận biết test bị skip

Maven có các thuộc tính skip thường gặp:

| Thuộc tính | Tác động thường gặp |
|---|---|
| `-DskipTests` | Bỏ thực thi test; test source thường vẫn được biên dịch |
| `-Dmaven.test.skip=true` | Bỏ cả biên dịch test và thực thi test ở các plugin hỗ trợ thuộc tính này |
| `-DskipITs` | Bỏ integration test của Failsafe khi dự án cấu hình thuộc tính này |
| `-Dtest=...` | Chọn class/method cho Surefire, không phải cache |
| Plugin/profile skip config | Có thể bỏ test theo cấu hình trong POM hoặc profile |

Các thuộc tính cần được xem xét cùng cấu hình plugin và profile đang hoạt động. Một property trong command line có thể ghi đè property trong POM, nhưng custom profile hoặc plugin riêng có thể dùng tên thuộc tính khác.

Ví dụ cấu hình skip trong Surefire:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>PIN_COMPATIBLE_VERSION</version>
    <configuration>
        <skipTests>false</skipTests>
    </configuration>
</plugin>
~~~

Đoạn XML minh họa việc cấu hình không skip test. Dự án cần pin phiên bản plugin và kiểm tra profile đang hoạt động. Không suy đoán rằng test đã chạy chỉ vì goal Surefire xuất hiện trong log.

## 11. Maven: yêu cầu chạy lại test

Để yêu cầu Surefire không bỏ test theo hai thuộc tính skip phổ biến:

~~~bash
mvn -DskipTests=false -Dmaven.test.skip=false test
~~~

Muốn làm sạch output Maven trước khi chạy unit test:

~~~bash
mvn -DskipTests=false -Dmaven.test.skip=false clean test
~~~

Chọn một method:

~~~bash
mvn -DskipTests=false -Dmaven.test.skip=false \
  -Dtest=OrderApiTest#createsOrder test
~~~

Chạy integration test qua Failsafe:

~~~bash
mvn -DskipITs=false verify
~~~

Các lệnh này vẫn chịu ảnh hưởng của profile, plugin configuration, include/exclude và test discovery. Kiểm tra log Surefire/Failsafe và report sau khi chạy. Nếu dự án có Maven build cache extension hoặc plugin skip tùy chỉnh, cần kiểm tra cấu hình riêng; Maven core không có một cặp tùy chọn phổ quát tương đương hoàn toàn với `--rerun-tasks` và `--no-build-cache` của Gradle.

## 12. Maven local repository không phải cache kết quả test

Maven local repository, thường ở thư mục `.m2/repository`, lưu dependency và plugin đã tải. Khi Maven dùng lại JAR từ local repository, nó không cần tải lại từ remote repository. Việc này không có nghĩa kết quả test được tái sử dụng.

Một số lệnh thường bị hiểu nhầm:

- `mvn -o test` chạy ở chế độ offline, dùng dependency có sẵn nếu đáp ứng yêu cầu; không tự động bỏ test.
- `mvn -U test` yêu cầu kiểm tra cập nhật snapshot/release metadata theo chính sách Maven; không phải lệnh rerun test.
- `mvn clean test` xóa output build rồi chạy lifecycle đến test; không xóa local dependency repository.
- `mvn dependency:purge-local-repository` tác động đến dependency local; không phải cách chuẩn để buộc test method chạy lại.

Không xóa toàn bộ local repository chỉ để xác minh test execution. Việc đó có thể làm build chậm, cần truy cập mạng và không giải quyết nguyên nhân test bị skip.

## 13. Maven build cache extension và plugin bên ngoài

Maven core truyền thống không cung cấp trạng thái task outcome đồng nhất như `UP-TO-DATE` hoặc `FROM-CACHE` của Gradle. Tuy nhiên, dự án có thể cài Maven Build Cache Extension hoặc plugin nội bộ để tái sử dụng output của project/lifecycle.

Khi extension hoặc plugin cache được bật, cần xác minh:

- Goal hoặc module nào được cache.
- Cache key bao gồm source, dependency, profile, property và môi trường nào.
- Cache entry có thể chứa report test hay không.
- Log cho biết project được bỏ qua hoặc output được khôi phục như thế nào.
- Có cách tắt cache theo tài liệu của đúng extension/version hay không.
- Các test có side effect hoặc phụ thuộc trạng thái bên ngoài có được loại khỏi cache không.

Không áp dụng một property disable cache giả định cho mọi Maven extension. Tên tùy chọn và phạm vi ảnh hưởng phụ thuộc extension. Hãy đọc log khởi động và cấu hình extension đang được project nạp; nếu không xác định được, báo cáo rõ đây là giới hạn xác minh.

## 14. Surefire rerun failing tests không phải cache hit

Surefire có thể được cấu hình chạy lại test fail bằng thuộc tính `rerunFailingTestsCount`. Đây là retry trong cùng lần chạy, không phải khôi phục output từ build cache.

Ví dụ cấu hình:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>PIN_COMPATIBLE_VERSION</version>
    <configuration>
        <rerunFailingTestsCount>2</rerunFailingTestsCount>
    </configuration>
</plugin>
~~~

Nếu test fail lần đầu nhưng pass ở lần retry, báo cáo cần giữ lịch sử lần fail và retry. Không nên chỉ ghi trạng thái cuối PASS mà bỏ mất dấu hiệu flaky. Retry có thể giúp giảm tác động tạm thời của lỗi không ổn định, nhưng không chứng minh nguyên nhân đã được xử lý.

Với Gradle, cơ chế retry thường đến từ plugin hoặc cấu hình test framework bổ sung; không mặc định mọi Gradle Test task có retry tự động. Ghi số attempt, kết quả từng attempt và lý do retry.

## 15. Report có thể cũ dù file vẫn tồn tại

Test report thường được ghi vào output directory và có thể vẫn còn từ lần chạy trước. Việc nhìn thấy file XML hoặc HTML không đủ để chứng minh test vừa chạy.

Vị trí thường gặp:

| Build tool | Report unit test | Report integration test |
|---|---|---|
| Gradle | `build/reports/tests/test` và `build/test-results/test` | Tùy task, thường theo tên task trong `build/reports` và `build/test-results` |
| Maven Surefire | `target/surefire-reports` | Không phải nơi mặc định của Failsafe |
| Maven Failsafe | Không phải report unit test | `target/failsafe-reports` |

Khi đánh giá report, kiểm tra:

- Thời điểm file được tạo hoặc khôi phục.
- Run ID, build ID hoặc metadata liên kết.
- Selector và danh sách test trong report.
- Thời gian bắt đầu/kết thúc của suite.
- Số test, số skipped/aborted và trạng thái từng case.
- Log task outcome của build tool.
- Report có thuộc commit và môi trường hiện tại hay không.

Nếu output được khôi phục từ cache, report có thể phản ánh lần chạy tạo cache entry trước đó. Không diễn giải timestamp của file đơn lẻ nếu build tool bảo toàn metadata hoặc archive không cung cấp thời điểm đáng tin cậy. Hãy đối chiếu với task outcome và Run ID.

## 16. Phân biệt task đã chạy với test case đã chạy

Một task test có thể thực thi nhưng không có test case nào được thực hiện. Một số nguyên nhân:

- Filter không khớp class hoặc method.
- Không có test source hoặc test engine phù hợp.
- Tất cả test bị disabled/ignored.
- Test bị abort do assumption hoặc điều kiện môi trường.
- Plugin cấu hình include/exclude sai.
- Integration test không được gọi đúng lifecycle phase.
- Runner không discovery được test do package hoặc classpath.

Cần báo cáo riêng:

| Cấp | Câu hỏi cần trả lời |
|---|---|
| Build invocation | Lệnh build nào đã được gọi? |
| Task/goal | Task Gradle hoặc goal Maven nào được thực thi? |
| Discovery | Có bao nhiêu test được tìm thấy? |
| Execution | Có bao nhiêu test method/invocation thực sự bắt đầu? |
| Result | Bao nhiêu PASS, FAIL, SKIPPED, ABORTED? |
| Cache/skip | Có task nào UP-TO-DATE, FROM-CACHE hoặc bị skip? |

Một task được thực thi không có nghĩa toàn bộ test plan đã được kiểm tra. Số test thực tế cần đối chiếu với số dự kiến trong selector và suite.

## 17. Cách xác minh một lần chạy thực sự mới

Để xác nhận test chạy lại trong lần hiện tại, thu thập nhiều loại bằng chứng:

1. **Build log:** task outcome không phải UP-TO-DATE hoặc FROM-CACHE; không có skip flag làm bỏ test.
2. **Run identity:** Run ID hoặc CI job ID duy nhất gắn với log và report.
3. **Test events:** thời điểm bắt đầu/kết thúc từng test hoặc suite trong lần chạy hiện tại.
4. **Report:** XML/HTML có test count và kết quả tương ứng với selector.
5. **Environment fingerprint:** commit, JDK, build tool, dependency, dataset và cấu hình.
6. **Execution evidence:** log runner hoặc event listener cho thấy test method đã được gọi.
7. **Comparison:** đối chiếu với lần chạy trước để nhận diện output cũ hoặc cache restore.

Không dựa duy nhất vào thời gian tổng của lệnh. Một lần chạy cache hit có thể rất nhanh; một lần test thật cũng có thể nhanh nếu suite nhỏ. Thời gian chỉ là tín hiệu bổ trợ.

## 18. Ví dụ: đọc hai lần chạy Gradle

Lần thứ nhất:

~~~text
> Task :compileTestJava
> Task :test
BUILD SUCCESSFUL
~~~

Nếu report ghi nhận các test được chạy và task không có hậu tố cache/skip, đây là bằng chứng cho thấy task test đã thực thi.

Lần thứ hai, không có thay đổi input/output:

~~~text
> Task :compileTestJava UP-TO-DATE
> Task :test UP-TO-DATE
BUILD SUCCESSFUL
~~~

Build thành công, nhưng task test không chạy lại. Report có thể vẫn hiện kết quả của lần trước.

Nếu lần thứ hai hiển thị:

~~~text
> Task :test FROM-CACHE
BUILD SUCCESSFUL
~~~

Output test được khôi phục từ cache; test không chạy trong lần hiện tại.

Muốn xác minh lại:

~~~bash
./gradlew test --rerun-tasks --no-build-cache --info
~~~

Sau đó kiểm tra log task và report mới. Nếu vẫn thấy SKIPPED hoặc NO-SOURCE, cần điều tra điều kiện skip hoặc test discovery; các tùy chọn trên không tự tạo test source hay ghi đè mọi chính sách skip.

## 19. Ví dụ: đọc Maven log và Surefire report

Một lần chạy Maven bình thường có thể hiển thị:

~~~text
[INFO] --- maven-surefire-plugin:...:test (...) @ orders-service ---
[INFO] Running com.acme.orders.OrderApiTest
[INFO] Tests run: 12, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
~~~

Đây là dấu hiệu Surefire đã chạy test class và báo số lượng test. Cần đối chiếu XML report trong `target/surefire-reports` với build ID và thời gian thực thi.

Nếu log hiển thị:

~~~text
[INFO] Tests are skipped.
~~~

thì goal Surefire đã được gọi nhưng test execution bị skip. Kiểm tra `skipTests`, `maven.test.skip`, profile và plugin config.

Nếu compiler ghi “Nothing to compile” nhưng Surefire vẫn liệt kê test class và test count, điều đó có nghĩa compile được tối ưu còn test vẫn chạy. Không nhầm incremental compilation với test result reuse.

## 20. Cấu hình CI/CD để không báo PASS giả

Pipeline nên làm rõ khi nào được phép tái sử dụng output và khi nào bắt buộc thực thi test mới.

Một chính sách có thể gồm:

- Pull request: chạy test liên quan thay đổi và smoke suite theo chính sách.
- Main branch: chạy regression hoặc suite bắt buộc; không dùng cache cho test có side effect chưa được kiểm soát.
- Nightly: chạy suite mở rộng, có thể bật cache cho task thuần và tái lập.
- Release candidate: buộc thực thi test cần thiết trên build và môi trường đã định danh.
- Investigation: chạy lại test cụ thể với cùng dataset, cấu hình và evidence.

Với Gradle, job yêu cầu test thực thi mới có thể dùng:

~~~bash
./gradlew test --rerun-tasks --no-build-cache --info
~~~

Với Maven, job unit test có thể dùng:

~~~bash
mvn -DskipTests=false -Dmaven.test.skip=false clean test
~~~

Nếu dùng Maven cache extension hoặc plugin riêng, thêm bước kiểm tra cấu hình và cách tắt cache theo tài liệu của extension. Không coi `clean` là bảo đảm duy nhất.

Pipeline nên thất bại hoặc đánh dấu trạng thái riêng nếu số test được discovery bằng zero ngoài chủ đích. Không cho phép một report cũ hoặc cache restore được tính như bằng chứng thực thi mới nếu tiêu chí pipeline yêu cầu chạy lại.

## 21. Thiết kế input để cache không che giấu thay đổi

Cache chỉ đúng khi cache key phản ánh mọi yếu tố làm thay đổi output. Với test, những yếu tố này có thể gồm:

- Test source và production source.
- Runtime classpath và phiên bản test framework.
- Test filter, tag và suite selector.
- JDK, hệ điều hành hoặc kiến trúc nếu ảnh hưởng hành vi.
- Feature flag và cấu hình ứng dụng.
- Dataset version, schema version và seed revision.
- Endpoint hoặc loại service giả lập.
- Locale, timezone và clock policy.
- Biến môi trường không nhạy cảm có ảnh hưởng kết quả.

Không đưa secret vào cache key hoặc log. Dùng version ID hoặc fingerprint an toàn thay cho giá trị bí mật. Nếu test phụ thuộc vào trạng thái mutable của dịch vụ bên ngoài, chỉ khai báo URL không đủ để đại diện cho trạng thái dịch vụ; cần quyết định rõ test có được cache hay luôn phải thực thi.

Không cache task có side effect không thể tái tạo hoặc output không đầy đủ. Ví dụ test gửi email thật, tạo giao dịch ở sandbox dùng chung hoặc thay đổi dữ liệu ở hệ thống ngoài có thể không phù hợp với cache result.

## 22. Các tình huống dễ gây hiểu nhầm

| Quan sát | Diễn giải sai thường gặp | Cách hiểu đúng |
|---|---|---|
| Build SUCCESSFUL | Tất cả test vừa chạy và pass | Build thành công; cần xem task outcome và test report |
| Test task UP-TO-DATE | Test được chạy nhanh | Task không được thực thi trong lần này |
| Test task FROM-CACHE | Test vừa chạy ở worker khác trong job hiện tại | Output được khôi phục từ cache entry trước đó |
| Compiler báo Nothing to compile | Maven bỏ test | Chỉ bước compile không cần làm lại; Surefire vẫn có thể chạy |
| XML report còn tồn tại | Report thuộc lần chạy hiện tại | Có thể là report cũ hoặc output cache |
| Surefire goal xuất hiện | Test đã chạy | Có thể goal bị skip theo cấu hình |
| Task có execution log | Mọi test case đã chạy | Cần xem discovery, filters, disabled và aborted |
| Rerun test pass | Flaky test đã được sửa | Chỉ chứng minh attempt mới pass; cần điều tra lần fail |

## 23. Checklist xác minh trước khi công bố kết quả

~~~markdown
# Test execution versus cache checklist

## Build configuration
- [ ] Xác định task/goal thực sự được gọi
- [ ] Kiểm tra Gradle UP-TO-DATE và FROM-CACHE
- [ ] Kiểm tra Gradle SKIPPED và NO-SOURCE
- [ ] Kiểm tra Maven skipTests và maven.test.skip
- [ ] Kiểm tra Failsafe và skipITs nếu có integration test
- [ ] Kiểm tra Maven build cache extension/plugin nếu được cài

## Test discovery and execution
- [ ] Selector, class, method, package và tag đúng
- [ ] Có số test được discovery như dự kiến
- [ ] Đã phân biệt disabled, skipped, aborted và not discovered
- [ ] Có bằng chứng test method thực sự bắt đầu trong Run ID hiện tại
- [ ] Retry/attempt được ghi riêng

## Cache and reports
- [ ] Biết dependency cache, configuration cache và task output cache khác nhau
- [ ] Biết report được tạo mới hay khôi phục từ cache
- [ ] Report liên kết với commit, build ID và Run ID
- [ ] Input cache key phản ánh dataset/configuration có ảnh hưởng kết quả

## Force execution when required
- [ ] Gradle dùng --rerun-tasks --no-build-cache khi cần chạy mới
- [ ] Maven tắt skip flags và kiểm tra plugin/extension cache
- [ ] Đã xác minh log và report sau khi chạy
- [ ] Không dùng riêng clean hoặc build success làm bằng chứng
~~~

Checklist cần điều chỉnh theo cấu trúc project. Nếu có nhiều module, task hoặc profile, ghi rõ module nào đã chạy và module nào bị bỏ qua.

## 24. Duy trì tính trung thực của kết quả test

Cache là công cụ tối ưu hiệu năng, không phải bằng chứng chất lượng tự thân. Có thể tái sử dụng output cho task thuần, bất biến và có input đầy đủ. Với test cần xác minh trạng thái mới của môi trường, dữ liệu hoặc dịch vụ, cần thực thi thật và thu thập evidence của lần chạy hiện tại.

Mỗi báo cáo nên phân biệt task executed, UP-TO-DATE, FROM-CACHE, SKIPPED, NO-SOURCE và số test method thực tế đã chạy. Với Maven, phân biệt dependency reuse, incremental compilation, Surefire/Failsafe execution và các plugin cache tùy chọn. Với Gradle, phân biệt dependency cache, configuration cache, up-to-date check và build cache.

Chuỗi truy vết cần duy trì từ **lệnh build → task/goal → cache/skip outcome → test discovery → test execution events → report/evidence → Run ID và commit**. Khi chuỗi này rõ ràng, nhóm có thể tăng tốc build mà vẫn biết chính xác test nào đã chạy, kết quả nào được tái sử dụng và phần nào cần được xác minh lại.

