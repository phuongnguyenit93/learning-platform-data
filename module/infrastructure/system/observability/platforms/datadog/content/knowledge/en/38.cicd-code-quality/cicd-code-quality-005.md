# Thu thập kết quả JUnit và thông tin Git của bài kiểm thử

Một job CI báo lỗi chưa cho biết kiểm thử nào thất bại. Một báo cáo kiểm thử có tên và stack trace nhưng thiếu commit lại chưa cho biết lỗi thuộc phiên bản mã nào. Để điều tra chất lượng mã trong Datadog, cần ghép hai phần: kết quả thực thi của test và ngữ cảnh Git tại thời điểm thực thi.

Bài học trình bày cách đưa báo cáo JUnit XML vào Datadog, giữ đúng repository, nhánh hoặc tag, commit và cấu hình chạy. Ví dụ xuyên suốt là dịch vụ `checkout-api`: nhóm muốn tìm một test lỗi trên JDK 21, mở đúng commit đã được kiểm tra và phân biệt lỗi kiểm thử với lỗi tải báo cáo. Đây là dữ liệu minh họa; lệnh cần được điều chỉnh cho repository và môi trường CI thực tế trước khi sử dụng.

## 1. Xác định dữ liệu cần thu thập

Có ba loại kết quả thường xuất hiện cạnh nhau trong CI:

| Dữ liệu | Đơn vị quan sát | Câu hỏi có thể trả lời |
| --- | --- | --- |
| Kết quả job/pipeline | Một công việc hoặc lần chạy CI | Quy trình nào lỗi, thời gian nằm ở công việc nào? |
| Kết quả kiểm thử | Suite và từng test được thực thi | Test nào đạt, lỗi, bị bỏ qua hoặc chạy chậm? |
| Kết quả tải dữ liệu | Một thao tác chuyển báo cáo | Báo cáo có được tìm thấy và chuyển đi thành công không? |

Ba loại này không thay thế nhau. Job có thể lỗi trước khi khởi chạy test nên không sinh XML. Test có thể thất bại nhưng báo cáo vẫn được tạo đầy đủ. Việc tải báo cáo có thể thất bại sau khi tất cả test đều đạt. Nếu chỉ dựa vào một exit code ở cuối job, nhóm dễ hiểu sai nguyên nhân.

JUnit XML là định dạng chứa kết quả kiểm thử; nhiều framework ngoài JUnit cũng xuất được định dạng này. Datadog cho phép tải các báo cáo đó, đồng thời khuyến nghị instrumentation gốc khi cần thông tin thời gian chính xác hơn hoặc distributed tracing cho integration test. Cần chọn đường thu thập phù hợp với framework và mức chi tiết mong muốn. [Tải báo cáo JUnit XML vào Datadog](https://docs.datadoghq.com/tests/setup/junit_xml/).

Trong bài này, đường dữ liệu được chọn là tải XML. Không mặc định chạy thêm instrumentation gốc để gửi cùng một tập test. Khi chuyển từ XML sang SDK, nhóm cần kiểm tra tập dữ liệu có chồng lặp hay không trước khi dùng số lượng và tỷ lệ lỗi để ra quyết định.

## 2. Đọc một báo cáo JUnit XML trước khi tải

Báo cáo cần được tạo bởi test runner hoặc bộ xuất báo cáo của framework. Không dùng việc đổi phần mở rộng của một log thành `.xml` để thay cho báo cáo có cấu trúc.

Ví dụ sau chỉ minh họa cấu trúc và các tình huống cần kiểm tra; không phải báo cáo mới của một lần chạy thật:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="CheckoutValidationTest"
             tests="4" failures="1" errors="1" skipped="1" time="1.600">
    <testcase classname="shop.checkout.CheckoutValidationTest"
              name="accepts_valid_cart" time="0.250" />
    <testcase classname="shop.checkout.CheckoutValidationTest"
              name="rejects_expired_coupon" time="0.300">
      <failure type="AssertionError" message="Expected rejection">
        Coupon was accepted in this demonstration.
      </failure>
    </testcase>
    <testcase classname="shop.checkout.CheckoutValidationTest"
              name="loads_shipping_rule" time="1.050">
      <error type="FixtureSetupError" message="Fixture unavailable" />
    </testcase>
    <testcase classname="shop.checkout.CheckoutValidationTest"
              name="supports_legacy_coupon" time="0.000">
      <skipped message="Scenario disabled in this configuration" />
    </testcase>
  </testsuite>
</testsuites>
```

Để nghiệm thu báo cáo của framework đang dùng, người phụ trách nên kiểm tra:

- Suite có tên và có các phần tử testcase dự kiến.
- Tên test đủ ổn định để nhận diện cùng một test qua các lần chạy.
- Test lỗi có thông tin mô tả lỗi; test bỏ qua vẫn được phân biệt với test đã thực thi thành công.
- Các bộ đếm tổng hợp phù hợp với các testcase bên trong.
- Thời gian và timestamp, nếu có, được hiểu theo quy ước của reporter.

Ở ví dụ, suite có bốn testcase: một đạt, hai không đạt theo hai dạng báo cáo lỗi và một bị bỏ qua. Khi đọc Datadog, cần đối chiếu ý nghĩa kết quả thực tế thay vì đòi hỏi giao diện giữ nguyên mọi nhãn XML. Đặc biệt, một testcase có `<error>` không phải là bằng chứng thao tác tải lên bị lỗi; đó là dữ liệu kết quả do reporter ghi.

Không sửa báo cáo để biến tình huống lỗi thành thành công hoặc tạo testcase cho công việc chưa chạy. Nếu runner chết trước khi ghi xong XML, cần giữ bằng chứng job bị ngắt và xử lý việc báo cáo thiếu. Một file rỗng không đại diện cho “không có test thất bại”.

### Tên test là một phần của chất lượng dữ liệu

Giả sử reporter ghi tên `accepts_valid_cart_20261129_090001` ở lần đầu và tên khác theo giờ ở lần sau. Người đọc khó biết đây là cùng logic được chạy lại hay một test mới. Nên để tên thể hiện hành vi ổn định; dữ liệu thay đổi theo mỗi lần chạy thuộc về ngữ cảnh thực thi.

Với parameterized test, hai trường hợp `coupon=expired` và `coupon=valid` cần được phân biệt bằng khả năng của reporter hoặc metadata phù hợp. Không gom tất cả về một tên rồi suy luận rằng một kết quả duy nhất đại diện cho mọi tham số. Việc reporter xuất được XML chưa tự chứng minh nó đã giữ đủ chi tiết tham số mà nhóm cần.

## 3. Chuẩn bị đường dẫn và môi trường tải báo cáo

Hãy xác định đầu ra của test runner trong chính repository đang làm việc. Ví dụ nhóm quy ước:

```text
reports/
  junit/
    checkout-unit.xml
    checkout-integration.xml
```

Đây là quy ước của ví dụ, không phải đường dẫn bắt buộc của Datadog. Maven, Gradle hoặc các runner khác có thể dùng thư mục khác; cần trỏ tới XML thực tế của lần chạy hiện tại.

CLI `datadog-ci junit upload` nhận đường dẫn file hoặc thư mục. Theo tài liệu CLI, chế độ mặc định và chế độ tự tìm đệ quy có hành vi khác nhau; khi dùng `--auto-discovery` cần kiểm tra phiên bản và mẫu tên file được hỗ trợ. Cách rõ ràng khi bắt đầu là chỉ định các file hoặc thư mục báo cáo đã biết. [Tài liệu lệnh JUnit của datadog-ci](https://github.com/DataDog/datadog-ci/blob/master/packages/plugin-junit/README.md).

Trước khi tải, cần phân biệt các trường hợp:

| Hiện trạng | Hành động phù hợp |
| --- | --- |
| Thư mục có XML mới của lần chạy | Dùng đúng phạm vi file đó |
| Test lỗi nhưng XML đã hoàn tất | Vẫn thực hiện bước tải kết quả |
| Job lỗi trước khi test chạy | Báo thiếu kết quả kiểm thử; kiểm tra log của job |
| Có XML từ lần chạy cũ trong workspace dùng lại | Loại khỏi tập đầu vào của lần chạy mới |
| Các shard tạo file cùng tên | Giữ thư mục riêng để tránh ghi đè khi gom artifact |
| Một thư mục có cả XML cấu hình và XML kết quả | Chọn đầu vào cụ thể thay vì tải cả thư mục rộng |

Đối với CI lặp lại nhiều lần, nên để báo cáo trong thư mục sạch hoặc thư mục phân biệt theo lần thử. Mục tiêu là biết file nào thuộc lần chạy hiện tại. Không dùng thao tác dọn dẹp rộng vào cuối job làm mất báo cáo trước bước tải.

CLI cần được cài sẵn trong image hoặc được cài bằng một bước chuẩn bị đã được nhóm kiểm soát phiên bản. Không để bước tải sau lỗi test phụ thuộc vào một công cụ chưa từng được cài hoặc một thư mục chưa được chuyển sang job hiện tại. Ghi lại phiên bản CLI trong bằng chứng thiết lập để có thể lặp lại quy trình khi reporter hoặc CI thay đổi.

## 4. Tải thử một tập báo cáo có phạm vi rõ ràng

Theo hướng dẫn Datadog, dùng API key qua `DATADOG_API_KEY`, chọn site bằng `DATADOG_SITE`, đặt môi trường qua `DD_ENV` và chỉ định service kiểm thử. API key nên được CI cấp từ secret vào môi trường của bước tải. [Cấu hình JUnit uploader](https://docs.datadoghq.com/tests/setup/junit_xml/).

Ví dụ Bash, giả sử CLI đã có trong PATH và secret đã được CI cung cấp:

```bash
export DD_ENV=ci
export DATADOG_SITE=datadoghq.com

datadog-ci junit upload \
  --service checkout-api \
  --tags team:checkout \
  reports/junit/checkout-unit.xml \
  reports/junit/checkout-integration.xml
```

`datadoghq.com` là site minh họa; phải đổi theo organization đích. `checkout-api` là dịch vụ hoặc thư viện được kiểm thử, không phải tên ngẫu nhiên của runner. `ci` mô tả môi trường kiểm thử; nếu tải thử ở máy cá nhân, dùng một giá trị thể hiện phạm vi đó để tránh trộn với dữ liệu CI.

CLI có `--dry-run` để xem cách nó xử lý đầu vào mà chưa thực hiện bước tải cuối. Có thể dùng khi kiểm tra đường dẫn:

```bash
datadog-ci junit upload \
  --service checkout-api \
  --dry-run \
  reports/junit/checkout-unit.xml
```

Dry run không xác nhận dữ liệu đã xuất hiện trong Datadog hoặc kết nối thật đã hoạt động. Sau đó vẫn cần một lần tải có kiểm soát và đối chiếu kết quả. [Chế độ dry run của CLI](https://github.com/DataDog/datadog-ci/blob/master/packages/plugin-junit/README.md).

Giữ phạm vi service và env ổn định trong các lần chạy cùng loại. Nếu mỗi lần tải dùng một service mới, lịch sử test bị chia nhỏ và nhóm khó xem lại diễn biến trên cùng đối tượng.

## 5. Giữ lại báo cáo khi kiểm thử thất bại

Dữ liệu lỗi thường có giá trị điều tra cao nhất. Nếu bước tải chỉ chạy khi mọi lệnh trước đó thành công, tập dữ liệu sẽ thiên về các lần kiểm thử đạt. Khi đó biểu đồ trông tốt hơn thực tế vì chính các lần lỗi lại không được thu thập.

### 5.1. Ví dụ bước sau kiểm thử trong GitHub Actions

Đoạn dưới minh họa các step trong một job đã checkout mã và có CLI. Script `./ci/run-tests.sh` là script do repository cung cấp, chịu trách nhiệm xuất XML vào `reports/junit/`; phải thay bằng lệnh thực tế của dự án.

```yaml
steps:
  # Các bước checkout, cài runtime và cài CLI nằm trước đoạn này.
  - name: Run project tests
    run: ./ci/run-tests.sh

  - name: Upload JUnit results
    if: ${{ always() }}
    env:
      DATADOG_API_KEY: ${{ secrets.DATADOG_API_KEY }}
      DATADOG_SITE: datadoghq.com
      DD_ENV: ci
    run: >-
      datadog-ci junit upload
      --service checkout-api
      reports/junit/
```

GitHub áp dụng điều kiện thành công mặc định nếu không chỉ định hàm kiểm tra trạng thái; `always()` cho phép step được xét chạy ngay cả khi trước đó lỗi hoặc workflow bị hủy. Đây là ví dụ dùng ở step tải dữ liệu sau kiểm thử. [Hàm điều kiện trạng thái của GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#status-check-functions).

Điều kiện này không khôi phục được runner đã mất hoặc file XML chưa từng được ghi. Nếu workflow bị hủy giữa lúc runner tạo báo cáo, bước tải có thể không có đầu vào hoàn chỉnh. Vì vậy cần kiểm tra cả lần test thất bại có XML và lần job bị ngắt trước khi có XML.

Đừng thêm `continue-on-error` vào bước test chỉ để bước tải chạy tiếp. Trong ví dụ, step test giữ nguyên kết luận; điều kiện của step tải giải quyết việc thu thập sau lỗi. Nếu nhóm có chính sách khác, cần ghi rõ chính sách đó và cách kết quả job được tính.

### 5.2. Ví dụ script Bash giữ riêng hai kết quả

Trong CI không có cơ chế post-step phù hợp, có thể dùng một script điều phối. Mẫu dưới giả định script kiểm thử sinh báo cáo trong thư mục chỉ dành cho lần chạy hiện tại. Nó thực hiện chính sách: lỗi test có ưu tiên khi trả exit code; nếu test đạt nhưng tải lỗi, job cũng báo lỗi để nhóm biết thu thập chưa hoàn tất.

```bash
#!/usr/bin/env bash
set -u
set +e

./ci/run-tests.sh
tests_rc=$?

datadog-ci junit upload \
  --service checkout-api \
  reports/junit/
upload_rc=$?

printf 'tests_exit_code=%s upload_exit_code=%s\n' \
  "$tests_rc" "$upload_rc"

if [ "$tests_rc" -ne 0 ]; then
  exit "$tests_rc"
fi
exit "$upload_rc"
```

Đây là script độc lập để minh họa, không phải đoạn cần dán vào mọi shell đang chạy. `set +e` cho phép thực hiện bước tải sau lệnh kiểm thử lỗi; hai mã được lưu ngay sau từng lệnh. Không chạy script kiểm thử bằng command substitution, không dùng `|| true` để làm mất kết quả gốc.

Chính sách khác có thể để lỗi thu thập không chặn merge nhưng phải có tín hiệu theo dõi riêng. Dù chọn cách nào, cần phân biệt “test failed” với “upload failed”. Chỉ một dòng “job failed” không đủ cho người xử lý.

## 6. Gắn đúng thông tin Git của mã đã được kiểm thử

Bộ thông tin cần xác nhận là repository, commit đầy đủ và nhánh hoặc tag. Tên tác giả, người commit, thời gian và thông điệp commit bổ sung ngữ cảnh nhưng không thay thế commit hash.

| Trường ngữ cảnh | Ý nghĩa | Sai lệch dễ gặp |
| --- | --- | --- |
| Repository URL | Mã nguồn thuộc dự án nào | Lấy repository của job tải thay cho dự án tạo báo cáo |
| Commit SHA | Phiên bản mã đã thực thi | Dùng commit mới nhất của nhánh tại thời điểm tải |
| Branch hoặc tag | Lát cắt để xem lịch sử | Dùng tên nhánh mặc định cho mọi lần chạy |
| Thông tin author/committer | Ai tạo và ghi nhận thay đổi | Trộn thông tin từ một commit khác |
| Cấu hình test | Hệ điều hành, runtime, biến thể | Gom nhiều môi trường thành một kết quả khó giải thích |

JUnit XML có thể được chuyển giữa các máy, còn thông tin Git thường đến từ môi trường CI và checkout. Vì vậy bước tải cần nhìn thấy đúng ngữ cảnh của bước đã chạy test. Không giả định một XML tự chứa toàn bộ thông tin nguồn chỉ vì trong tên file có chữ `checkout`.

Datadog hỗ trợ tự phát hiện thông tin Git từ CI và `.git`; các biến `DD_GIT_*` cung cấp thủ công có ưu tiên cao hơn dữ liệu phát hiện. Khi override, cần giữ các trường nhất quán với cùng một commit. [Thu thập và xử lý metadata Git thiếu hoặc không nhất quán](https://docs.datadoghq.com/cicd/troubleshooting/tests/).

### 6.1. Khi chạy và tải trong cùng checkout

Cách ít phải chuyển ngữ cảnh nhất là chạy uploader trong checkout đã chạy kiểm thử, trước khi thư mục bị dọn. Trước lần thiết lập đầu tiên, có thể kiểm tra HEAD bằng lệnh chỉ đọc:

```bash
git rev-parse --verify HEAD
```

Lệnh trả về định danh revision đang được checkout và báo lỗi nếu không xác minh được. Dùng nó để đối chiếu với commit dự kiến trong job; không dùng một hash rút gọn nhìn giống nhau để kết luận mọi trường đã đúng. [Tài liệu git-rev-parse](https://git-scm.com/docs/git-rev-parse).

Nếu job có bước đổi checkout sau khi test xong, hãy nhận diện commit trước bước đổi đó. Việc uploader tự đọc repository sau một thao tác chuyển nhánh có thể không còn phản ánh nguồn đã tạo XML. Cũng cần giữ nguyên các biến CI liên quan hoặc cung cấp bộ metadata đã được xác nhận.

### 6.2. Khi thiếu `.git` hoặc tải từ job khác

Có thể cung cấp metadata qua biến môi trường. Ví dụ dưới giả định `TESTED_COMMIT_SHA` và `TESTED_BRANCH` đã được lấy và lưu cùng artifact ở bước tạo báo cáo. Chúng không phải biến chuẩn mà mọi CI tự có.

```bash
: "${TESTED_COMMIT_SHA:?Missing commit recorded by the test job}"
: "${TESTED_BRANCH:?Missing branch recorded by the test job}"

export DD_GIT_REPOSITORY_URL=https://github.com/example-shop/checkout-api.git
export DD_GIT_COMMIT_SHA="$TESTED_COMMIT_SHA"
export DD_GIT_BRANCH="$TESTED_BRANCH"
unset DD_GIT_TAG

datadog-ci junit upload \
  --service checkout-api \
  reports/junit/
```

Tên biến chính thức mà CLI dùng để nhận repository, SHA, branch và tag được thể hiện trong bộ xử lý metadata do người dùng cung cấp. Các trường bổ sung có nhóm biến riêng cho thông tin commit author và committer. [Bộ ánh xạ biến Git của datadog-ci](https://github.com/DataDog/datadog-ci/blob/master/packages/base/src/helpers/user-provided-git.ts).

URL trong ví dụ phải được thay bằng repository thật, không chứa token trong URL. Nếu đang kiểm thử một tag, dùng `DD_GIT_TAG` tương ứng và không giữ một `DD_GIT_BRANCH` cũ trong môi trường. Trường nào không biết cần được xác minh tại nguồn; không điền `main` hoặc email của người vận hành chỉ để làm đủ dữ liệu.

Trong mô hình job test → artifact → job upload, nên đóng gói ngữ cảnh cùng artifact. Một thiết kế ghi chép có thể gồm:

```text
report-set: checkout-unit / lần thử 2 / shard 1
repository: URL repository được kiểm thử
commit: hash đầy đủ ghi tại bước chạy test
ref-kind: branch
ref-name: feature/coupon
test-configuration: linux, jdk21
source-job-url: URL job sinh báo cáo
files: danh sách XML thuộc tập báo cáo
```

Đây là đề xuất cấu trúc artifact của nhóm, không phải file cấu hình được Datadog tự đọc. Bước tải phải chuyển các giá trị đã xác nhận sang tham số hoặc biến môi trường mà công cụ hỗ trợ. Chỉ chuyển XML mà không chuyển ngữ cảnh có thể làm kết quả bị gán cho job upload và checkout của nó.

### 6.3. Pull request head và merge commit

Trên GitHub Actions, sự kiện `pull_request` thường dùng SHA của merge commit cho `GITHUB_SHA`; head commit của nhánh pull request là một giá trị khác. [Ngữ cảnh pull_request của GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request).

Điều cần xác định là mã nào thực sự đã được kiểm thử. Nếu CI kiểm thử kết quả merge, không đổi metadata thành head commit chỉ vì người đọc quen nhìn head. Nếu workflow checkout head một cách tường minh, cần kiểm tra metadata phát hiện còn phù hợp hay không.

Ví dụ nhóm đổi checkout để chạy lại một commit cũ phục vụ điều tra. Biến CI có thể vẫn mô tả commit kích hoạt job, trong khi XML được tạo từ commit cũ. Chỉ đổi SHA rồi giữ thông điệp và tác giả của commit mới cũng tạo một bản ghi mâu thuẫn. Thiết kế metadata nên là một bộ nhất quán, được lấy ở thời điểm chạy test.

## 7. Phân biệt cấu hình, shard và lần thử

Cùng một commit có thể được kiểm thử trên Linux/JDK 17 và Linux/JDK 21. Hai kết quả khác nhau theo cấu hình là thông tin cần giữ để điều tra. Không gán cả hai về một cấu hình chung rồi kết luận test có hành vi ngẫu nhiên.

Datadog sử dụng các thuộc tính môi trường như `os.platform` và `runtime.version` để nhận diện cấu hình kiểm thử. Có thể cung cấp qua tags của uploader. [Metadata cấu hình của JUnit uploader](https://docs.datadoghq.com/tests/setup/junit_xml/).

Ví dụ một job chỉ chạy test trên Linux và JDK 21:

```bash
datadog-ci junit upload \
  --service checkout-api \
  --tags team:checkout \
  --tags os.platform:linux \
  --tags runtime.version:21 \
  reports/junit/jdk21/
```

Các giá trị phải mô tả môi trường đã thực thi test. Nếu một job upload tổng hợp XML của cả hai JDK rồi áp dụng `runtime.version:21` cho toàn bộ, dữ liệu của JDK 17 cũng nhận giá trị sai. Một phương án đơn giản là tải riêng từng nhóm báo cáo đồng nhất về cấu hình.

Với sharding, nhóm chia tập test thành nhiều phần để chạy song song. Điều cần theo dõi là tính đầy đủ của tập báo cáo, không phải chỉ số lượng job đã thành công:

| Vấn đề | Hệ quả có thể quan sát | Cách thiết kế đầu vào |
| --- | --- | --- |
| Hai shard ghi cùng tên file vào cùng thư mục artifact | Một file có thể bị ghi đè | Giữ thư mục hoặc tên artifact phân biệt |
| Một shard lỗi trước khi xuất XML | Thiếu một phần test | Theo dõi trạng thái shard và tập báo cáo dự kiến |
| Tải cả báo cáo gốc lẫn bản sao đã gom | Tập đầu vào bị lặp | Chọn một nguồn file cho mỗi phần kết quả |
| Retry dùng lại thư mục báo cáo cũ | Trộn lần thử trước với lần mới | Phân tách đầu ra theo lần thử |
| Upload lại cùng artifact vì job gửi lỗi giữa chừng | Khó xác định phần đã được nhận | Giữ bằng chứng upload và đối chiếu trước khi gửi lại rộng |

Không giả định mọi lần tải lại đều tự được khử trùng lặp theo cách nhóm mong muốn. Cũng không tự xóa báo cáo thất bại ban đầu chỉ vì một lần retry đã đạt. Muốn phân tích tỷ lệ đạt ngay lần đầu hoặc chi phí chạy lại, cần giữ được ngữ cảnh của từng lần thử thay vì chỉ giữ kết quả thuận lợi nhất.

Một quy tắc vận hành có thể áp dụng là: mỗi tập artifact được tạo bởi một job/lần thử xác định, có danh sách XML rõ ràng và được một bước upload chịu trách nhiệm. Khi retry bước upload, giữ nguyên mô tả artifact; khi chạy lại test, tạo tập kết quả mới. Quy tắc này giúp phân biệt chạy lại công việc với gửi lại dữ liệu của công việc cũ.

## 8. Kiểm tra dữ liệu đã nhận trong Datadog

Bắt đầu bằng một lần chạy nhỏ có kết quả đã biết. Ghi lại service, env, khoảng thời gian, repository, commit, cấu hình và một test lỗi có chủ đích trong môi trường thực hành. Những giá trị này là bộ đối chiếu cho kết quả upload.

Test Optimization Explorer có các mức Session, Module, Suite và Test; Test Runs cho phép tìm kiếm theo tags và xem từng thực thi. Chọn đúng mức để so sánh, vì số session và số test trả lời các câu hỏi khác nhau. [Test Optimization Explorer](https://docs.datadoghq.com/tests/explorer/).

Quy trình kiểm chứng:

1. Mở **Software Delivery → Test Optimization → Test Runs** trong đúng organization đích.
2. Chọn khoảng thời gian bao phủ lần thực thi và lọc service/env đã dùng.
3. Tìm một test có tên và kết quả biết trước trong XML.
4. Mở chi tiết để so sánh suite, tên test, trạng thái, thời gian và mô tả lỗi.
5. Kiểm tra repository, commit, nhánh hoặc tag có phản ánh đúng nguồn chạy test không.
6. Kiểm tra cấu hình runtime/hệ điều hành, sau đó so sánh các test còn lại trong phạm vi mong đợi.

Nếu có dữ liệu ở Test Runs nhưng không thấy ở Test Health theo repository, Datadog hướng dẫn kiểm tra Git metadata. Việc nhận được test event và việc đặt nó đúng lịch sử repository là hai điều kiện cần được xác nhận riêng. [Xử lý dữ liệu có ở Test Runs nhưng thiếu ở Test Health](https://docs.datadoghq.com/cicd/troubleshooting/tests/).

### Không dùng duy nhất thông báo upload thành công làm bằng chứng

Bộ uploader kiểm tra cấu trúc XML trước khi tạo tập file để tải; mã triển khai có bước xác nhận root `testsuite` hoặc `testsuites`. Tuy nhiên, đầu vào hợp lệ về cú pháp chưa chứng minh toàn bộ test đã được thu thập theo mong đợi. [Mã xử lý upload JUnit chính thức](https://github.com/DataDog/datadog-ci/blob/master/packages/plugin-junit/src/commands/upload.ts).

Ví dụ, upload một file hợp lệ chứa hai testcase sẽ không tự chứng minh suite thực tế có đủ 200 test. Nếu reporter chỉ xuất một shard hoặc uploader chọn nhầm file, chuyển dữ liệu vẫn có thể hoạt động trong khi phạm vi bị thiếu. Khi nghiệm thu cần so sánh tập test dự kiến của chính cấu hình và lần thử đó.

Cũng cần biết đang so sánh số lượt thực thi hay số test được nhóm thành định danh. Một test chạy qua nhiều cấu hình hoặc tham số có thể được trình bày khác một tập test tên duy nhất. Trước khi kết luận “mất 10 test”, hãy giữ nguyên cùng cách lọc, cùng mức và cùng đơn vị đối chiếu giữa nguồn và Datadog.

## 9. Bổ sung log có mục đích

Khi cần nội dung chẩn đoán, uploader có tùy chọn `--logs` để thu thập log nằm trong báo cáo XML. Đây là mở rộng có chủ đích; file XML chứa kết quả test và việc chuyển nội dung đó thành logs là hai phạm vi thu thập khác nhau. [Tùy chọn log của CLI](https://github.com/DataDog/datadog-ci/blob/master/packages/plugin-junit/README.md).

Để quyết định bật log, có thể dùng một test lỗi thực hành và kiểm tra phần mô tả lỗi hiện có đã đủ điều tra hay chưa. Nếu cần thêm stdout/stderr, xem reporter đang ghi nội dung nào trước khi chuyển đi. Không đưa toàn bộ payload khách hàng hoặc biến môi trường vào test output chỉ để có thêm ngữ cảnh.

Nên đặt giới hạn dữ liệu ngay ở nguồn sinh: mức log phù hợp, nội dung lỗi tập trung vào điều kiện kiểm thử và artifact lớn được quản lý riêng. Khi mở rộng sang nhiều repository, theo dõi khối lượng XML và log bổ sung cùng nhu cầu điều tra, thay vì bật log chi tiết vô thời hạn cho mọi test.

## 10. Bài thực hành đối chiếu

Trong repository thực hành, chuẩn bị một tập test nhỏ có các kết quả biết trước. Mục tiêu là xác nhận đường thu thập và Git metadata, không phải tạo một bộ test chất lượng hoàn chỉnh cho ứng dụng.

| Lần chạy | Tình huống chuẩn bị | Điều phải đối chiếu |
| --- | --- | --- |
| A | Tất cả test đạt | Tên, suite, số test theo phạm vi và commit |
| B | Một test thất bại | Step upload vẫn chạy; test lỗi và thông tin lỗi xuất hiện |
| C | Một test bị bỏ qua | Không hiểu test bỏ qua thành đã đạt |
| D | Cùng commit, hai runtime | Mỗi tập kết quả mang đúng cấu hình |
| E | Báo cáo được chuyển sang job upload | Git metadata vẫn thuộc job tạo báo cáo |
| F | Test không khởi chạy do lỗi chuẩn bị | Không có XML được phân biệt với kết quả toàn bộ test đạt |

Với mỗi lần chạy, ghi lại bằng chứng ở ba lớp:

```text
Nguồn:
  URL job, lần thử, commit, cấu hình test

Artifact:
  đường dẫn XML, thời điểm tạo, tập testcase dự kiến

Datadog:
  service/env, test tìm thấy, kết quả, Git metadata

Đối chiếu:
  đã khớp / chênh lệch cần giải thích
```

Bảng ghi chép này phục vụ học và nghiệm thu, không phải định dạng dữ liệu tự động được uploader nhận. Dùng XML mới do runner tạo cho các lần thử; không lấy báo cáo minh họa cũ rồi gán cho commit đang đứng ở thời điểm upload.

Kết thúc thực hành, một người khác cần mở được test lỗi, xác nhận cấu hình gây lỗi và quay về đúng mã nguồn được kiểm thử. Nếu chỉ tìm được tên test nhưng không xác định commit, đường thu thập vẫn thiếu phần ngữ cảnh cốt lõi của bài học.

## 11. Khoanh vùng lỗi khi dữ liệu chưa khớp

| Hiện tượng | Kiểm tra trước | Hướng xử lý tiếp |
| --- | --- | --- |
| CLI không tìm thấy file | Thư mục làm việc, đường dẫn và artifact tải về | Chọn phạm vi XML đúng; xác nhận báo cáo đã được sinh |
| Test lỗi nhưng không có dữ liệu | Điều kiện chạy step upload | Tách đường thu thập khỏi điều kiện test thành công |
| Chỉ một phần test xuất hiện | File theo từng shard/module và testcase bên trong | Kiểm tra phạm vi chọn file, file bị ghi đè hoặc reporter thiếu dữ liệu |
| XML bị bỏ qua | Cấu trúc, tên suite và thông báo CLI | Sửa cấu hình reporter thay vì tạo kết quả giả |
| Commit sai | Checkout tại lúc test và lúc upload | Chuyển cùng artifact bộ Git metadata đã xác nhận |
| Tên tác giả và SHA không khớp | Các nguồn metadata và biến override | Xác lập một bộ metadata cùng commit |
| Hai runtime trông như một | Tags và tập file của từng cấu hình | Tải các nhóm đồng nhất với metadata đúng |
| Pipeline có lỗi nhưng test đều đạt | Vị trí lỗi trong job | Phân biệt lỗi build/runner/upload với kết quả kiểm thử |
| Dữ liệu lặp sau retry | Tập artifact và lịch sử upload | Phân biệt test được chạy lại với báo cáo được tải lại |

Đối với JUnit upload, Datadog nêu tên suite bị thiếu và timestamp báo cáo ngoài giới hạn tiếp nhận là những nguyên nhân khiến test bị loại. Khi xử lý báo cáo cũ, cần kiểm tra giới hạn hiện hành thay vì đổi timestamp để làm nó giống kết quả mới. [Xử lý JUnit report bị thiếu test](https://docs.datadoghq.com/cicd/troubleshooting/tests/).

Khi sửa một nguyên nhân, dùng một tập kết quả nhỏ để xác nhận trước khi gửi lại lượng lớn. Lưu thông báo lỗi đã loại thông tin nhạy cảm, phiên bản CLI, đường dẫn được chọn và URL nguồn CI; các dữ liệu đó hữu ích hơn việc chỉ ghi “Datadog chưa lên”.

## 12. Tiêu chí hoàn tất thu thập

Đường thu thập có thể được bàn giao trong phạm vi đã chọn khi nhóm xác nhận:

- Reporter tạo XML mới, có tên suite/test và kết quả giải thích được.
- Uploader chọn đúng tập file, chạy được sau lỗi test và không che mất kết quả gốc.
- Service, env và cấu hình chạy ổn định, phản ánh đối tượng kiểm thử thực tế.
- Repository, commit, nhánh hoặc tag khớp mã đã thực thi; chuyển artifact không làm đổi ngữ cảnh.
- Shard và retry không làm mất, ghi đè hoặc trộn báo cáo giữa các lần chạy.
- Dữ liệu trong Test Runs được đối chiếu bằng test cụ thể, thay vì chỉ dựa vào exit code upload.
- Có người sở hữu cấu hình reporter, bước tải và cách xử lý sự cố thu thập.

Từ nền dữ liệu này, nhóm có thể điều tra test lỗi theo commit, so sánh cấu hình runtime và xem lại những lần chạy chậm. Khi cần đi sâu vào lời gọi ứng dụng, dependency hoặc tài nguyên runner, bổ sung tín hiệu tương ứng và kiểm chứng cách liên kết; kết quả JUnit là điểm bắt đầu để biết test nào cần điều tra và nó đã kiểm tra phiên bản mã nào.
