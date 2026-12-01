# Phân biệt lỗi sản phẩm với kiểm thử không ổn định

Một job kiểm thử thất bại trong GitLab CI/CD không tự động có nghĩa sản phẩm có lỗi. Nguyên nhân có thể nằm trong mã ứng dụng, chính bài kiểm thử, dữ liệu dùng chung, dịch vụ phụ trợ hoặc môi trường Runner. Ngược lại, một kiểm thử chỉ thất bại thỉnh thoảng vẫn có thể đang phát hiện một lỗi thật, chẳng hạn race condition, deadlock hoặc lỗi đồng bộ trong hệ thống phân tán.

Kiểm thử không ổn định (flaky test) là kiểm thử cho kết quả không nhất quán khi chạy lại trong những điều kiện được cho là tương đương, mà không có thay đổi tương ứng trong mã hoặc đầu vào. Hiện tượng này mô tả sự thiếu ổn định của kết quả; nó chưa xác định được nguyên nhân. Muốn phân loại đúng, nhóm cần thu thập bằng chứng, tái hiện có kiểm soát và kiểm tra cả sản phẩm lẫn cách kiểm thử.

Trong quy trình GitLab CI/CD, việc phân biệt này giúp quyết định khi nào cần sửa ứng dụng, sửa test, xử lý Runner/dịch vụ phụ trợ hoặc tạm cách ly một test đang gây nhiễu. Mục tiêu là giữ tín hiệu chất lượng đáng tin cậy và không để retry che khuất lỗi thật.

## 1. Phân biệt lỗi sản phẩm, lỗi kiểm thử và lỗi môi trường

Ba nhóm nguyên nhân thường gặp:

| Nhóm | Bản chất | Dấu hiệu thường thấy |
| --- | --- | --- |
| Lỗi sản phẩm (product defect) | Ứng dụng không đáp ứng yêu cầu hoặc vi phạm thuộc tính đúng đắn | Kết quả thực tế sai, dữ liệu mất hoặc trùng, API trả trạng thái sai, race condition, crash hay deadlock |
| Lỗi kiểm thử (test defect/flaky test) | Test có giả định không đúng, phụ thuộc thứ tự, thời gian hoặc trạng thái dùng chung | Cùng commit và đầu vào nhưng test lúc pass lúc fail; test riêng lẻ chạy ổn nhưng chạy cả suite lại lỗi |
| Lỗi môi trường/hạ tầng | Runner, hệ điều hành, mạng, dịch vụ phụ trợ hoặc tài nguyên không đáp ứng điều kiện chạy | Runner system failure, image pull lỗi, database chưa sẵn sàng, hết disk/RAM, timeout do máy quá tải |

Các nhóm có thể chồng lấn. Ví dụ, một API phản hồi chậm có thể do test dùng thời gian chờ quá ngắn, nhưng cũng có thể do ứng dụng bị deadlock hoặc truy vấn cơ sở dữ liệu suy giảm hiệu năng. Không thể kết luận chỉ dựa vào việc chạy lại lần thứ hai thành công.

### Lỗi sản phẩm không nhất thiết tái hiện giống nhau mỗi lần

Một số lỗi sản phẩm mang tính xác suất hoặc phụ thuộc lịch thực thi:

- Hai request cập nhật cùng một bản ghi có thể tạo lost update.
- Hai thread cùng truy cập trạng thái chia sẻ có thể gây race condition.
- Tác vụ bất đồng bộ có thể hoàn tất sau khi ứng dụng đã đọc trạng thái cũ.
- Hệ thống phân tán có thể gặp timeout, retry hoặc thông điệp đến sai thứ tự.
- Rò rỉ tài nguyên có thể chỉ xuất hiện sau nhiều lần chạy hoặc khi tải tăng.

Vì vậy, test fail một lần rồi pass không đủ để gắn nhãn flaky test. Cần xem test có đang phát hiện hành vi không đúng của sản phẩm trong một lịch thực thi hợp lệ hay không.

## 2. Nhận diện dấu hiệu từ kết quả pipeline

Một số dấu hiệu giúp định hướng điều tra:

| Dấu hiệu | Khả năng cần kiểm tra |
| --- | --- |
| Cùng test, cùng commit, cùng môi trường nhưng kết quả thay đổi | Test không ổn định, phụ thuộc thời gian/thứ tự hoặc lỗi cạnh tranh trong sản phẩm |
| Test fail ổn định trên mọi lần chạy | Lỗi sản phẩm có thể tái hiện, assertion sai hoặc dữ liệu đầu vào không hợp lệ |
| Test pass riêng lẻ nhưng fail khi chạy cả suite | Trạng thái dùng chung, thứ tự test, resource bị rò rỉ hoặc chạy song song |
| Chỉ fail trên một loại Runner hoặc hệ điều hành | Khác biệt môi trường, filesystem, timezone, locale, shell hoặc cấu hình JDK |
| Nhiều job không liên quan cùng fail ở thời điểm gần nhau | Runner, mạng, registry, database dùng chung hoặc dịch vụ hạ tầng |
| Fail ở bước khởi tạo job trước khi test bắt đầu | Runner/executor, image pull, dependency download hoặc cấu hình job |
| Assertion báo kết quả nghiệp vụ sai và có thể tái hiện bằng request độc lập | Có cơ sở nghi ngờ lỗi sản phẩm |
| Test timeout khi chờ sự kiện không có giới hạn hoặc không có log trạng thái | Test có thể thiết kế sai; cũng cần loại trừ ứng dụng bị treo |

Các dấu hiệu chỉ là giả thuyết ban đầu. Luôn xác nhận bằng log, dữ liệu đầu vào, trace và lần chạy có kiểm soát.

## 3. Thu thập bằng chứng trước khi chạy lại

Trước khi bấm retry hoặc chạy lại pipeline, lưu thông tin của lần thất bại đầu tiên. Nếu chỉ giữ kết quả cuối cùng, nhóm có thể mất dấu hiệu quan trọng về lỗi không ổn định.

Thông tin nên thu thập:

- Commit SHA, branch/tag, pipeline ID, job ID và tên test thất bại.
- Runner ID, executor, image, hệ điều hành, kiến trúc CPU, phiên bản JDK và build tool.
- Lệnh test chính xác, tham số, biến cấu hình không nhạy cảm và thời gian bắt đầu/kết thúc.
- Stack trace, assertion expected/actual, log ứng dụng và log dịch vụ phụ trợ.
- Test chạy riêng hay chạy song song; thứ tự test trước đó nếu framework có cung cấp.
- Dữ liệu đầu vào, ID bản ghi thử nghiệm, random seed và trạng thái cleanup.
- JUnit report, screenshot, browser trace, thread dump hoặc network trace nếu phù hợp.

Không ghi token, password, private key hoặc dữ liệu cá nhân vào report/artifact. Nếu log có thể chứa thông tin nhạy cảm, hãy lọc trước khi lưu hoặc chia sẻ.

## 4. Quy trình điều tra có kiểm soát

Thực hiện theo từng bước và thay đổi một yếu tố mỗi lần. Mục đích là biết điều kiện nào làm kết quả thay đổi.

1. **Đóng băng đầu vào:** giữ nguyên commit SHA, test, dependency lockfile và cấu hình liên quan.
2. **Chạy lại test thất bại:** dùng cùng lệnh và môi trường nếu có thể; ghi lại kết quả của từng lần, kể cả pass.
3. **Chạy test riêng lẻ:** loại trừ ảnh hưởng của test khác và thứ tự suite.
4. **Chạy cả suite theo cách tuần tự:** so sánh với chế độ chạy song song để phát hiện trạng thái dùng chung.
5. **Giữ nguyên Runner rồi đổi môi trường:** thử một Runner khác hoặc image chuẩn hóa để xem lỗi có gắn với môi trường cụ thể không.
6. **Tái hiện hành vi sản phẩm độc lập:** dùng API request, integration test, log hoặc chương trình nhỏ để kiểm tra kết quả nghiệp vụ mà không phụ thuộc assertion của test ban đầu.
7. **Xác định nguyên nhân và sửa:** sửa ứng dụng, test hoặc hạ tầng; sau đó chạy lại test liên quan và suite để xác nhận.

Nếu test chỉ fail khi chạy song song, không nên dừng ở kết luận “tắt parallel là hết lỗi”. Chạy tuần tự có thể che một race condition thật trong ứng dụng. Cần kiểm tra cả việc test dùng chung dữ liệu và việc sản phẩm có hỗ trợ đồng thời đúng như yêu cầu hay không.

## 5. Các nguồn gây flaky test thường gặp

### Phụ thuộc thời gian và chờ cố định

Test dùng sleep hoặc một khoảng chờ cố định thường không ổn định giữa máy nhanh và máy chậm. Ví dụ, đợi 500 ms rồi kiểm tra một tác vụ bất đồng bộ có thể pass trên máy local nhưng fail trên Runner quá tải.

Thay vì chờ một khoảng thời gian cố định, hãy chờ điều kiện mong đợi với timeout giới hạn và thông báo lỗi có ngữ cảnh:

~~~java
await().atMost(Duration.ofSeconds(10))
    .until(() -> orderRepository.findById(orderId)
        .map(Order::isProcessed)
        .orElse(false));
~~~

Ví dụ dùng Awaitility để đợi trạng thái đơn hàng được cập nhật. Cần chọn timeout theo SLA và đặc tính hệ thống; không tăng timeout vô hạn để che hiệu năng suy giảm. Nếu điều kiện không đạt, report nên ghi trạng thái cuối, thời gian chờ và ID dữ liệu thử nghiệm.

### Dữ liệu hoặc trạng thái dùng chung

Test có thể phụ thuộc vào dữ liệu còn lại từ lần chạy trước, dùng chung một tài khoản hoặc cập nhật cùng một bản ghi. Khi test chạy song song, các thao tác có thể xen kẽ và làm assertion thất bại.

Nên:

- Tạo dữ liệu riêng cho mỗi test bằng ID duy nhất.
- Dọn dữ liệu sau test và bảo đảm cleanup chạy cả khi assertion thất bại.
- Tránh dùng chung tài khoản hoặc resource có trạng thái thay đổi nếu không cần thiết.
- Dùng transaction/fixture cô lập khi phù hợp.
- Không phụ thuộc vào thứ tự test; mỗi test phải tự chuẩn bị điều kiện đầu vào.

### Random, clock, timezone và locale

Test sinh dữ liệu ngẫu nhiên nhưng không ghi lại seed sẽ khó tái hiện. Test dùng đồng hồ thật có thể thất bại quanh thời điểm đổi ngày, múi giờ hoặc ranh giới tháng. Chuỗi ngày tháng và số thập phân cũng có thể khác theo locale.

Hãy cố định random seed trong test cần tính tái lập, inject Clock để kiểm soát thời gian, đặt timezone/locale rõ ràng và ghi lại seed khi test fail. Với test kiểm tra tính ngẫu nhiên, cần xác định tiêu chí xác suất và số lần thử phù hợp thay vì kỳ vọng một chuỗi kết quả cố định.

### Phụ thuộc dịch vụ bên ngoài

Database, message broker, browser, API bên thứ ba hoặc registry có thể chậm, giới hạn tần suất hoặc tạm thời không truy cập được. Test tích hợp nên kiểm tra readiness trước khi gửi request và thu thập log của service khi thất bại.

Khi mục tiêu là kiểm tra logic nghiệp vụ, dùng fake/mock có kiểm soát để loại bỏ phụ thuộc mạng không cần thiết. Khi mục tiêu là kiểm tra tích hợp thật, giữ dịch vụ trong môi trường thử nghiệm riêng và đặt timeout/retry theo hợp đồng của dịch vụ.

### Tài nguyên và song song hóa

Runner thiếu CPU/RAM, disk đầy, process cũ chưa kết thúc hoặc cổng mạng bị chiếm có thể làm test chậm và fail. Kiểm tra resource metrics, process, disk space và giới hạn concurrency trước khi thay đổi assertion.

Nếu test chỉ ổn định khi tắt parallel, xác định xem nguyên nhân là test dùng chung resource hay ứng dụng không an toàn khi chạy đồng thời. Chỉ giảm concurrency như biện pháp tạm thời khi đã ghi nhận rủi ro và có kế hoạch sửa.

## 6. Phân biệt lỗi assertion với lỗi hạ tầng

Lỗi assertion thường có bằng chứng về kết quả thực tế không khớp kết quả mong đợi. Lỗi hạ tầng thường xảy ra trước hoặc trong quá trình khởi tạo môi trường, kết nối dịch vụ hoặc thực thi Runner.

| Dạng lỗi | Ví dụ | Hướng xử lý đầu tiên |
| --- | --- | --- |
| Assertion failure | Expected PAID, actual PENDING | Kiểm tra logic nghiệp vụ, trạng thái dữ liệu và điều kiện đồng bộ |
| Exception từ ứng dụng | NullPointerException, IllegalStateException | Dùng stack trace và input để xác định lỗi mã |
| Test timeout | Không nhận được event trong thời hạn | Kiểm tra log ứng dụng, điều kiện chờ, tài nguyên và deadlock |
| Runner system failure | Runner bị mất kết nối hoặc executor lỗi | Kiểm tra Runner, máy host và log executor |
| Dependency/service startup failure | Database chưa sẵn sàng hoặc image không tải được | Kiểm tra health check, network, registry và cấu hình service |
| Environment mismatch | Java version hoặc timezone khác | Chuẩn hóa image, toolchain và biến môi trường |

Một timeout không mặc nhiên là lỗi hạ tầng. Nếu ứng dụng bị deadlock hoặc xử lý chậm hơn SLA, timeout là bằng chứng của lỗi sản phẩm. Hãy kiểm tra thread dump, trace và trạng thái dịch vụ trước khi phân loại.

## 7. Retry trong GitLab CI: dùng đúng phạm vi

GitLab hỗ trợ retry ở cấp job để thử lại job khi gặp một số loại lỗi. Retry hữu ích cho lỗi thực thi Runner đã được xác định, nhưng không nên dùng như cách xử lý mặc định cho mọi test thất bại.

Ví dụ chỉ retry khi Runner gặp lỗi hệ thống:

~~~yaml
unit-tests:
  stage: test
  script:
    - ./gradlew --no-daemon test
  retry:
    max: 1
    when:
      - runner_system_failure
~~~

Trong ví dụ, job chỉ được thử lại tối đa một lần khi GitLab phân loại lỗi là runner_system_failure. Một assertion fail do script trả mã lỗi sẽ không được retry theo cấu hình này.

Không nên đặt retry: 2 hoặc retry: 1 không giới hạn điều kiện cho toàn bộ job test chỉ để pipeline xanh sau một lần chạy lại. Nếu lần đầu fail do lỗi sản phẩm và lần sau pass, pipeline xanh có thể che mất lỗi. Khi thật sự cần đo mức độ ổn định của test, hãy lưu lại kết quả từng lần và theo dõi tỷ lệ fail ở lần chạy đầu tiên.

### Retry ở framework kiểm thử

Một số framework có plugin retry test. Nếu sử dụng, cần ghi nhận số lần thử, kết quả lần đầu, kết quả cuối cùng và tên test được retry. Không chỉ báo trạng thái cuối cùng là pass.

Retry có thể giúp thu thập thêm bằng chứng, nhưng không sửa nguyên nhân. Nếu test chỉ pass ở lần thứ hai, hãy tạo issue điều tra, tìm nguyên nhân và đặt thời hạn xử lý. Với test kiểm tra concurrency, retry có thể làm giảm khả năng quan sát lỗi nên cần đặc biệt thận trọng.

## 8. Quản lý test không ổn định mà không mất tín hiệu chất lượng

Nếu một test đang gây nhiễu nghiêm trọng cho pipeline, nhóm có thể cách ly test trong thời gian sửa. Cách ly phải có chủ sở hữu, lý do, liên kết issue và thời hạn xem xét.

Một quy trình quản lý phù hợp:

1. Ghi nhận test, commit, lần fail, lần pass và bằng chứng tái hiện.
2. Tạo issue với owner và mức ảnh hưởng.
3. Nếu cần quarantine, chuyển test sang job riêng hoặc đánh dấu theo cơ chế của framework.
4. Giữ job quarantine hiển thị report và xu hướng fail; không xóa test khỏi hệ thống theo dõi.
5. Đặt thời hạn và điều kiện đưa test trở lại gate bắt buộc.
6. Sau khi sửa, chạy test lặp lại trên nhiều pipeline/Runner và xác nhận không còn bất ổn.

Không dùng allow_failure: true cho toàn bộ job kiểm thử quan trọng mà không có kiểm soát. Cấu hình đó có thể khiến pipeline tiếp tục dù test đang phát hiện lỗi. Nếu cần job quarantine không chặn phát hành, đặt tên rõ ràng, lưu report, tạo issue theo dõi và thông báo trạng thái này trong quy trình review.

Ví dụ tách test ổn định và test đang điều tra:

~~~yaml
stages:
  - test

required-tests:
  stage: test
  script:
    - ./gradlew --no-daemon stableTest
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml

quarantined-tests:
  stage: test
  allow_failure: true
  script:
    - ./gradlew --no-daemon flakyTest
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml
~~~

Đây là ví dụ minh họa cách tách phạm vi test; `stableTest` và `flakyTest` là các task tùy chỉnh cần được khai báo trong cấu hình Gradle để chọn hai nhóm test riêng. Không để job `required-tests` chạy lại các test đã được tách sang job quarantine. Nếu framework dùng tag, hãy cấu hình bộ lọc để test quarantine bị loại khỏi gate bắt buộc và chỉ chạy trong job riêng.

## 9. Xuất JUnit report để giữ bằng chứng trong GitLab

GitLab có thể hiển thị JUnit test report từ artifact. Với Gradle, kết quả JUnit thường nằm trong build/test-results/test/; với Maven Surefire, thường nằm trong target/surefire-reports/.

Ví dụ Gradle:

~~~yaml
java-tests:
  stage: test
  image: eclipse-temurin:17-jdk
  script:
    - ./gradlew --no-daemon test
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml
    paths:
      - build/test-results/test/
    expire_in: 7 days
~~~

when: always giúp lưu report ngay cả khi test fail. Report cho biết test nào thất bại, thời gian chạy và thông tin assertion mà framework xuất ra. Có thể bổ sung log ứng dụng hoặc trace đã được lọc dữ liệu nhạy cảm để hỗ trợ điều tra.

Ví dụ Maven:

~~~yaml
maven-tests:
  stage: test
  image: maven:3.9-eclipse-temurin-17
  script:
    - ./mvnw -B test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/surefire-reports/
    expire_in: 7 days
~~~

Không đưa thư mục chứa credential, file .env hoặc dữ liệu test nhạy cảm vào artifact. Đặt thời hạn lưu phù hợp và kiểm tra quyền truy cập report trong project.

## 10. Theo dõi tỷ lệ flaky và xu hướng chất lượng

Một test có một lần fail rồi pass không đủ để đo mức độ không ổn định. Cần theo dõi kết quả qua nhiều lần chạy với dữ liệu nhất quán.

Một số chỉ số hữu ích:

| Chỉ số | Cách hiểu |
| --- | --- |
| First-attempt failure rate | Tỷ lệ lần chạy đầu tiên thất bại, trước khi retry |
| Flaky-test rate | Tỷ lệ test có cả kết quả pass và fail trong các lần chạy tương đương |
| Retry recovery rate | Tỷ lệ job/test fail lần đầu nhưng pass sau retry |
| Failure recurrence | Tỷ lệ lỗi tái xuất hiện sau khi đã sửa |
| Quarantine age | Thời gian test ở trạng thái cách ly |
| Mean time to diagnose | Thời gian trung bình để xác định nguyên nhân |

Nên phân loại số liệu theo test, commit, Runner, OS, image và loại pipeline. Nếu nhiều test không liên quan cùng fail trên một Runner, nguyên nhân có thể nằm ở Runner hoặc dịch vụ chung. Nếu chỉ một test cụ thể dao động qua nhiều môi trường, kiểm tra logic test và hành vi ứng dụng.

Không tối ưu chỉ số bằng cách tăng retry hoặc xóa test. Chất lượng được cải thiện khi nguyên nhân được sửa và kết quả lần chạy đầu tiên trở nên đáng tin cậy hơn.

## 11. Cây quyết định điều tra nhanh

~~~mermaid
flowchart TD
    A[Test thất bại trong pipeline] --> B{Job có bắt đầu chạy script?}
    B -->|Không| C[Kiểm tra Runner, executor, image, network]
    B -->|Có| D{Kết quả có tái hiện cùng commit và đầu vào?}
    D -->|Có| E[Kiểm tra assertion, dữ liệu và hành vi sản phẩm]
    D -->|Không| F[Chạy lại có kiểm soát và lưu mọi lần thử]
    F --> G{Chỉ fail khi chạy song song hoặc theo thứ tự?}
    G -->|Có| H[Kiểm tra shared state, cleanup, race và concurrency]
    G -->|Không| I[Kiểm tra thời gian, random, dịch vụ và tài nguyên]
    E --> J{Sản phẩm vi phạm yêu cầu?}
    J -->|Có| K[Sửa product defect và thêm regression test]
    J -->|Không| L[Sửa test hoặc môi trường]
    H --> M[Phân loại test defect hay concurrency defect]
    I --> M
~~~

Cây quyết định giúp định hướng, không thay thế phân tích kỹ thuật. Khi có nghi ngờ về race condition hoặc lỗi đồng bộ, hãy giữ lại trace và chạy thử có kiểm soát trước khi quarantine.

## 12. Ví dụ quy trình xử lý một test không ổn định

Giả sử OrderServiceTest.shouldMarkOrderAsPaid thỉnh thoảng nhận PENDING thay vì PAID trên GitLab Runner.

1. Ghi lại commit SHA, order ID thử nghiệm, JUnit report và log của worker xử lý order.
2. Chạy riêng test nhiều lần với dữ liệu mới, ghi lại thời điểm gửi request và thời điểm worker hoàn tất.
3. Chạy suite tuần tự rồi song song. Nếu chỉ fail song song, kiểm tra việc dùng chung order ID hoặc trạng thái fixture.
4. Gọi API và truy vấn trạng thái bằng một test độc lập. Nếu ứng dụng vẫn trả PENDING sau thời hạn hợp đồng, có thể là lỗi xử lý bất đồng bộ hoặc worker.
5. Kiểm tra consumer lag, retry queue và log transaction. Nếu message bị xử lý trễ hoặc mất, điều tra sản phẩm; nếu test kiểm tra quá sớm, sửa cách chờ điều kiện.
6. Sau khi sửa, thêm regression test và chạy qua nhiều pipeline. Theo dõi first-attempt failure rate để xác nhận độ ổn định.

Không kết luận đây là flaky test chỉ vì một lần retry chuyển sang pass. Lần pass thứ hai có thể đơn giản là worker đã hoàn tất muộn sau khi test đầu tiên kiểm tra.

## 13. Thực hành

Tạo một test Java mô phỏng thao tác bất đồng bộ: gửi yêu cầu xử lý đơn hàng rồi chờ trạng thái chuyển sang COMPLETED. Ban đầu, dùng một khoảng sleep cố định và chạy test nhiều lần trên máy local lẫn GitLab Runner. Ghi nhận các lần pass/fail cùng thời gian xử lý.

Thay sleep bằng điều kiện chờ có timeout giới hạn, dùng dữ liệu riêng cho mỗi test và bảo đảm cleanup. Chạy test riêng lẻ, chạy suite tuần tự rồi chạy song song. Nếu lỗi chỉ xuất hiện khi chạy song song, kiểm tra cả trạng thái test dùng chung và tính an toàn đồng thời của service.

Tiếp theo, cấu hình JUnit report trong GitLab bằng artifacts:reports:junit và lưu report khi job fail. Thêm retry chỉ cho runner_system_failure, sau đó cố ý làm một assertion thất bại để xác nhận lỗi test không bị retry theo cấu hình đó. Ghi lại kết quả lần đầu, số lần retry và nguyên nhân cuối cùng.

Cuối cùng, chọn một test không ổn định trong môi trường lab, lập issue có owner và hạn xử lý, tạm tách test khỏi gate bắt buộc nếu cần, nhưng vẫn giữ report và theo dõi tuổi quarantine. Đưa test trở lại gate sau khi sửa và xác nhận nhiều lần chạy đầu tiên đều ổn định.

## Tài liệu tham khảo

- [GitLab Docs: Unit test reports](https://docs.gitlab.com/ci/testing/unit_test_reports/)
- [GitLab Docs: Retry failed jobs](https://docs.gitlab.com/ci/yaml/#retry)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Awaitility Usage Guide](https://github.com/awaitility/awaitility/wiki/Usage)
