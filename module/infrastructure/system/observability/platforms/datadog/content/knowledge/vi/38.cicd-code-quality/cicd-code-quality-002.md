# Thu thập pipeline, job, stage và trạng thái thực thi

Một lần kiểm tra mã nguồn kéo dài 18 phút có thể dành 12 phút đợi runner, 4 phút chạy test và 2 phút đóng gói. Nếu chỉ ghi một dòng “CI chậm”, nhóm vận hành chưa biết cần tăng runner, sửa test hay cải thiện quá trình tạo artifact. Tương tự, một pipeline màu xanh chưa chứng minh mọi công việc bên trong đều đã chạy: một job có thể bị bỏ qua theo điều kiện hoặc được phép thất bại.

Thu thập dữ liệu CI đúng cách tạo ra lịch sử có thể đối chiếu: lần chạy nào, cho commit nào, gồm những công việc gì, chạy vào lúc nào và kết thúc ra sao. Trong Datadog, dữ liệu này giúp nhóm phát triển điều tra lỗi và độ trễ trước khi phần mềm được đưa vào môi trường vận hành. Khi cần, nhóm có thể đi tiếp từ job sang log hoặc tài nguyên runner thay vì suy đoán từ một con số tổng.

Bài học tập trung vào CI Pipeline Visibility: nhận diện pipeline, stage, job, step và giữ đúng trạng thái của từng lần thực thi. Các ví dụ dùng tên dịch vụ `checkout-api`, repository `shop/checkout-api` và pipeline `checkout-ci`; đây là dữ liệu minh họa, không yêu cầu kết nối một tài khoản cụ thể.

## 1. Phân biệt định nghĩa pipeline với lần thực thi

Định nghĩa pipeline mô tả công việc sẽ làm: kiểm tra định dạng, biên dịch, chạy test, tạo artifact. Một lần thực thi là sự kiện cụ thể phát sinh từ định nghĩa đó, chẳng hạn lần chạy cho commit `a1b2c3d` lúc 09:00.

Ví dụ, cùng pipeline `checkout-ci` có thể xuất hiện ba lần:

| Pipeline | Lần chạy ở CI | Nhánh | Commit | Kết quả giả định |
| --- | --- | --- | --- | --- |
| `checkout-ci` | 701, lần thử 1 | `main` | `a1b2c3d` | Thành công |
| `checkout-ci` | 702, lần thử 1 | `feature/coupon` | `d4e5f6a` | Test thất bại |
| `checkout-ci` | 702, lần thử 2 | `feature/coupon` | `d4e5f6a` | Thành công |

Tên pipeline cho phép phân tích một loại quy trình qua nhiều ngày. Mã lần chạy và lần thử cho phép mở đúng sự kiện cần điều tra. Commit xác định phiên bản mã được kiểm tra. Ba yếu tố này trả lời ba câu hỏi khác nhau; không dùng một yếu tố thay cho tất cả.

Nếu đặt tên pipeline thành `checkout-ci-702-attempt-2`, mỗi lần chạy sẽ trở thành một tên mới và việc so sánh lịch sử khó hơn. Ngược lại, nếu dùng duy nhất commit làm ID lần chạy, hai lần chạy cùng commit sẽ không còn được phân biệt. Cách thiết kế hợp lý trong ví dụ là giữ `checkout-ci` ổn định và lưu danh tính riêng cho từng lần thử.

Dữ liệu quan sát cũng cần được tách khỏi kết quả kiểm thử chi tiết. “Job unit-test thất bại” cho biết vị trí trong pipeline; để biết test case nào thất bại cần dữ liệu kiểm thử hoặc log tương ứng. Pipeline hoàn tất cũng chưa xác nhận ứng dụng đang phục vụ người dùng tốt; việc đó cần tín hiệu sau triển khai như APM, logs và metrics của ứng dụng.

## 2. Nhìn pipeline dưới dạng cây thực thi

Datadog mô hình hóa lần thực thi CI bằng trace; các span biểu diễn những phần của quy trình. Pipeline là gốc bắt buộc. Stage nhóm các job và có thể không tồn tại ở một nhà cung cấp. Job biểu diễn công việc trên một node; step biểu diễn thao tác trong job khi integration hỗ trợ. Mức chi tiết thực tế phụ thuộc nhà cung cấp CI. [Mô hình dữ liệu pipeline của Datadog](https://docs.datadoghq.com/continuous_integration/guides/pipeline_data_model/).

Ví dụ dưới đây mô tả một hệ thống CI có stage:

```mermaid
flowchart TD
    P["Pipeline: checkout-ci / lần thử A"]
    P --> V["Stage: verify"]
    P --> K["Stage: package"]
    V --> L["Job: lint"]
    V --> U["Job: unit-test"]
    U --> S1["Step: cài dependency"]
    U --> S2["Step: chạy test"]
    K --> I["Job: build-image"]
```

Sơ đồ là cây quan hệ dữ liệu, không biểu diễn đầy đủ thứ tự phụ thuộc. Trong kịch bản này, `lint` và `unit-test` chạy song song; stage `package` bắt đầu sau khi phần kiểm tra đáp ứng điều kiện của CI.

| Cấp độ | Câu hỏi mà người điều tra thường đặt ra | Ví dụ quan sát |
| --- | --- | --- |
| Pipeline | Lần kiểm tra này có hoàn tất và mất bao lâu? | `checkout-ci`, lần thử A |
| Stage | Thời gian tập trung vào nhóm công việc nào? | `verify`, `package` |
| Job | Công việc cụ thể nào chậm hoặc lỗi? | `unit-test` trên runner Linux |
| Step | Trong job, thao tác nào chiếm thời gian? | Tải dependency hoặc chạy test |
| Command được instrument | Một lệnh quan trọng thực sự chạy bao lâu? | Lệnh lint hoặc build cụ thể |

Không cần tạo stage giả chỉ để cây trông đầy đủ. Chẳng hạn, integration GitHub Actions ánh xạ workflow thành pipeline, job thành job và step thành step; mô hình đó không có lớp stage riêng. Khi dùng nhiều nhà cung cấp, cần ghi rõ lớp nào có thật trước khi so sánh số lượng span. [Thiết lập GitHub Actions cho CI Visibility](https://docs.datadoghq.com/continuous_integration/pipelines/github/).

## 3. Chọn đường thu thập phù hợp

Có hai đường chính: integration dành cho nhà cung cấp CI được hỗ trợ, hoặc gửi pipeline tùy chỉnh qua API. Hãy chọn một đường làm nguồn chính cho cùng một lần thực thi. Việc vừa tự gửi toàn bộ pipeline vừa bật integration tạo pipeline tương đương có thể làm tập dữ liệu khó đối chiếu nếu hai nguồn dùng danh tính khác nhau.

### 3.1. Ví dụ với integration GitHub Actions

Theo hướng dẫn Datadog, integration thu thập workflow qua GitHub App. Quy trình gồm tạo hoặc dùng App phù hợp, cấp quyền `Actions: Read Only`, cài App vào tài khoản/tổ chức và bật CI Visibility cho tài khoản hoặc repository cần theo dõi. Giao diện thiết lập có thể nằm dưới **Software Delivery → CI/CD Optimization** hoặc CI Visibility tùy giao diện. [Hướng dẫn GitHub Actions chính thức](https://docs.datadoghq.com/continuous_integration/pipelines/github/).

Khi áp dụng cho repository minh họa, người phụ trách cần xác định cụ thể:

1. Datadog organization nào sẽ nhận dữ liệu của `shop/checkout-api`.
2. GitHub App đã được cài vào đúng tài khoản và có quyền xem repository đó hay chưa.
3. Repository đã được bật thu thập CI hay chỉ được kết nối cho một tính năng GitHub khác.
4. Một lần chạy mẫu nào sẽ được dùng để so sánh giữa hai hệ thống.

Đầu ra mong đợi là mở được một workflow cụ thể trong Datadog và quay lại đúng URL ở GitHub. Chỉ nhìn thấy tên repository trong danh sách integration chưa chứng minh dữ liệu thực thi đã được nhận.

Việc instrument một lệnh riêng là bước mở rộng khi muốn thấy chi tiết hơn trong job. Datadog cung cấp cú pháp `datadog-ci trace --name <tên> -- <lệnh>` cho các nhà cung cấp tương thích. Span lệnh giúp đo phần thực thi lệnh, tách khỏi các thao tác chuẩn bị hay dọn dẹp của job. [Custom commands trong pipeline trace](https://docs.datadoghq.com/continuous_integration/pipelines/custom_commands/).

Ví dụ khái niệm:

```shell
datadog-ci trace --name "lint" -- npm run lint
```

Đây là lệnh chạy trong môi trường CI đã được cấu hình theo hướng dẫn tương ứng, không phải lệnh bắt buộc để integration GitHub App nhận pipeline cơ bản. Chỉ thêm instrumentation khi có câu hỏi cần trả lời, ví dụ “lint chậm hay cài dependency chậm?”, và xác minh span lệnh được gắn vào đúng job.

### 3.2. Với CI tùy chỉnh

Nếu quy trình chưa được integration phù hợp bao phủ, có thể gửi sự kiện qua HTTP tới `POST /api/v2/ci/pipeline`, dùng API endpoint đúng Datadog site và header `DD-API-KEY`. Schema phân biệt tài nguyên pipeline, stage, job và step; cần chọn đúng cấu trúc cho từng cấp. [API gửi pipeline event](https://docs.datadoghq.com/api/latest/ci-visibility-pipelines/send-pipeline-event/).

Trước khi viết bộ gửi, nên xây một bảng ánh xạ giữa dữ liệu nguồn và dữ liệu cần quan sát. Ví dụ:

| Dữ liệu nguồn trong CI giả định | Ý nghĩa cần giữ khi gửi |
| --- | --- |
| Tên workflow `checkout-ci` | Tên ổn định để gom lịch sử |
| Build 702, attempt 2 | Danh tính riêng của lần thử |
| Job `unit-test`, biến thể `jdk=21` | Tên công việc và biến thể chạy |
| Thời điểm runner nhận việc | Mốc bắt đầu thực thi |
| Thời điểm job kết thúc | Mốc kết thúc thực thi |
| Kết luận của job | Trạng thái job theo quy tắc ánh xạ đã xác định |
| Repository, nhánh, commit | Ngữ cảnh mã nguồn |
| URL build và URL job | Đường quay về nguồn để kiểm chứng |

Bảng này là thiết kế ánh xạ, không phải JSON có thể gửi trực tiếp tới API. Bộ gửi thực tế phải đáp ứng các trường bắt buộc và enum của schema hiện hành; không thể thay toàn bộ yêu cầu bằng một bản log có chứa tên pipeline.

## 4. Giữ đúng danh tính và quan hệ cha con

Với API tùy chỉnh, tên pipeline ở stage, job, step phải trùng tên pipeline cha. ID thực thi cần duy nhất trong cùng cấp. Gửi lại ID cho những lần chạy khác nhau có thể khiến dữ liệu bị ghi đè hoặc hiển thị lẫn thuộc tính. Retry toàn bộ và retry một phần cần ID pipeline mới; `previous_attempt` liên kết lần trước, còn `partial_retry` đánh dấu retry một phần. [Quy tắc ID và retry](https://docs.datadoghq.com/continuous_integration/guides/pipeline_data_model/).

Đối với ví dụ `checkout-ci`, có thể suy nghĩ về danh tính theo ba nhóm:

- **Danh tính quy trình:** repository và tên pipeline. Nhóm này giúp gom các lần chạy cùng loại.
- **Danh tính thực thi:** ID lần chạy và lần thử. Nhóm này giúp xác định một sự kiện duy nhất.
- **Danh tính thành phần:** ID job/step của lần thử tương ứng, kèm quan hệ tới pipeline cha. Nhóm này giúp dựng lại cấu trúc bên trong.

Giả sử CI dùng build number `702` cho cả hai lần thử. Nếu bộ gửi lấy trực tiếp `702` làm danh tính duy nhất của cả hai, lần thất bại và lần thành công có thể bị trộn. Trong thiết kế tùy chỉnh, ứng dụng nên cấp một UUID riêng cho mỗi lần thử và duy trì bảng liên hệ với ID nguồn để có thể đối chiếu. Việc duy trì liên hệ này cũng giúp gửi lại sự kiện của cùng một lần thử mà không vô tình tạo một lần thử mới.

Ví dụ thiết kế dữ liệu nội bộ, không phải payload API:

```text
Quy trình:       shop/checkout-api + checkout-ci
Lần thử A:      build=702, attempt=1, execution_uuid=A
  unit-test:   job_execution_uuid=A-unit-test
  lint:        job_execution_uuid=A-lint

Lần thử B:      build=702, attempt=2, execution_uuid=B
  unit-test:   job_execution_uuid=B-unit-test
  previous:    A
```

`A`, `B` và các ID trong sơ đồ chỉ là ký hiệu để đọc; khi API yêu cầu UUID phải dùng giá trị đúng định dạng. Cũng cần phân biệt việc cập nhật tiến trình của một lần chạy với retry thực thi: cập nhật trạng thái không tạo ra một lần thử mới, còn chạy lại công việc là một sự kiện thực thi khác.

Với matrix job, chẳng hạn `jdk=17` và `jdk=21`, hai job có thể có cùng tên logic `unit-test` nhưng là hai thực thi riêng. Nếu chỉ lưu tên và bỏ biến thể, người điều tra không biết lỗi xuất hiện trên cấu hình nào. Ngược lại, không nên ghép mọi giá trị động vào tên job nếu có thể lưu chúng thành thuộc tính; tên logic ổn định giúp so sánh cùng một công việc theo thời gian.

## 5. Ánh xạ trạng thái theo đúng ý nghĩa

Trạng thái cần gắn với đúng cấp đang xét. Pipeline thành công, job thất bại và step bị bỏ qua là ba thông tin có thể cùng tồn tại nếu CI có điều kiện hoặc cho phép một lỗi nhất định. Bộ thu thập phải phản ánh kết luận của nguồn, đồng thời giữ dữ liệu thành phần để giải thích kết luận đó.

Với pipeline tùy chỉnh, các giá trị kết thúc trong schema API gồm `success`, `error`, `canceled`, `skipped`, `blocked`; nhánh schema cho tiến trình đang chạy dùng `running`. Không lấy nhãn hiển thị `Failure` rồi tự suy ra giá trị gửi API là `failed`. Các cấp khác có schema riêng, cần kiểm tra enum tương ứng. [Schema trạng thái của API](https://docs.datadoghq.com/api/latest/ci-visibility-pipelines/send-pipeline-event/).

Bảng sau diễn giải cách đọc tình huống, không thay thế bảng ánh xạ chính thức của từng integration:

| Tình huống nguồn | Cách hiểu khi điều tra | Điều không nên suy ra |
| --- | --- | --- |
| Công việc hoàn tất theo điều kiện thành công | Thành công ở cấp công việc đó | Mọi test case hoặc môi trường đều đã được kiểm tra |
| Lệnh kiểm tra trả lỗi và CI kết luận thất bại | Có thực thi nhưng không đạt điều kiện | Chắc chắn là lỗi mã nguồn; runner hoặc dependency cũng có thể gây lỗi |
| Người dùng hủy lần chạy cũ khi có commit mới | Lần chạy bị chấm dứt trước khi hoàn tất bình thường | Các test chưa chạy đều thất bại |
| Job không chạy vì điều kiện nhánh | Bị bỏ qua theo chính sách của CI | Job đã chạy và thành công |
| Quy trình chờ một quyết định thủ công | Cần xác định trạng thái chờ và thời gian liên quan theo provider | CPU runner đang bận toàn bộ thời gian chờ |
| Không có sự kiện kết thúc trong Datadog | Chưa đủ dữ liệu để kết luận | Thành công hoặc vẫn đang chạy chắc chắn |

### 5.1. Đừng tự tính trạng thái cha bằng cách đếm màu đỏ

Ví dụ nhóm quyết định để job `experimental-lint` được phép thất bại mà không chặn build. Job này phát hiện lỗi, trong khi `unit-test` và `build-image` đều thành công. Khi xem pipeline xanh, cần đọc chính sách CI để hiểu tại sao lỗi ở job thử nghiệm không làm pipeline thất bại.

Nếu bộ gửi tự chuyển pipeline thành lỗi chỉ vì có một job đỏ, dữ liệu Datadog sẽ khác kết luận của CI. Nếu bộ gửi đổi job đó thành thành công để khớp pipeline xanh, dữ liệu lại mất bằng chứng lỗi. Thiết kế cần giữ kết quả ở từng cấp và ngữ cảnh điều kiện đủ để giải thích, thay vì ép mọi cấp có cùng trạng thái.

Một ví dụ khác: job `publish` chỉ chạy trên `main`. Trên pull request, không có artifact được publish là hành vi đúng với thiết kế. Việc nghiệm thu dữ liệu phải biết trước job đó được bỏ qua; nếu coi sự vắng mặt của artifact là pipeline lỗi, quy tắc quan sát sẽ tạo báo động sai.

### 5.2. Thu thập tiến trình đang chạy và sự kiện cuối

API tùy chỉnh hỗ trợ sự kiện `running` rồi sự kiện kết thúc cho cùng pipeline, dùng cùng `unique_id`. Với running job, các sự kiện dùng cùng `id` và `pipeline_unique_id`; sự kiện cuối cung cấp thời điểm kết thúc. Datadog khuyến nghị bổ sung trường khi cập nhật tiến trình thay vì liên tục sửa giá trị cũ vì giao diện không luôn hiển thị giá trị mới nhất. [Gửi custom pipelines và running events](https://docs.datadoghq.com/continuous_integration/pipelines/custom/).

Ví dụ dòng thời gian do bộ thu thập thiết kế:

```text
09:00:00  lần thử A bắt đầu      → pipeline A: running
09:00:05  unit-test bắt đầu     → job thuộc A: running
09:04:12  unit-test kết thúc    → cùng job: error, có mốc end
09:04:20  lần thử A kết thúc    → cùng pipeline A: error, có mốc end
09:06:00  chạy lại công việc    → lần thử B, quan hệ về A
```

Nếu báo `running` với ID A nhưng báo kết thúc bằng một ID hoàn toàn khác, người quan sát có thể nhìn thấy một bản ghi treo và một bản ghi mới. Đây là lỗi liên kết dữ liệu cần sửa ở bộ gửi, không phải bằng cách đổi tất cả bản ghi đang chạy thành thành công sau một thời gian cố định.

Không phải provider nào cũng đưa ra tiến trình theo cùng cách. Ví dụ GitHub Actions có thể hiển thị pipeline đang queued hoặc waiting bằng trạng thái Running trong Datadog. Vì vậy, để biết công việc đã được runner xử lý hay chưa cần xem thêm dữ liệu thời gian và chi tiết nguồn. [Khả năng running pipelines của GitHub Actions](https://docs.datadoghq.com/continuous_integration/pipelines/github/).

## 6. Giữ riêng thời gian chờ, thời gian chạy và tổng thời gian

Một giá trị duration chỉ hữu ích khi người đọc biết nó đo khoảng nào. Trước khi gửi hoặc sử dụng dữ liệu, hãy xác định mốc tạo yêu cầu, mốc bắt đầu chạy trên runner, mốc kết thúc công việc và khoảng chờ phê duyệt nếu có. Khi tự gửi API, `start` là thời điểm bắt đầu chạy, không cộng thời gian nằm trong hàng đợi; timestamp dùng RFC3339. `queue_time` có đơn vị mili giây. [Trường thời gian trong API](https://docs.datadoghq.com/api/latest/ci-visibility-pipelines/send-pipeline-event/).

Ví dụ tự xây để phân biệt các đại lượng:

| Sự kiện | Thời điểm |
| --- | --- |
| CI nhận yêu cầu | 10:00 |
| Có runner và bắt đầu pipeline | 10:03 |
| Hai job kiểm tra bắt đầu | 10:03 |
| `lint` kết thúc | 10:05 |
| `unit-test` kết thúc | 10:09 |
| `build-image` chạy sau kiểm tra | 10:09–10:13 |

Từ những mốc này:

- Người gửi yêu cầu đợi 13 phút từ 10:00 đến 10:13.
- Khoảng trước khi có runner là 3 phút.
- Khoảng thực thi pipeline trong ví dụ là 10 phút.
- Tổng thời lượng ba job là 2 + 6 + 4 = 12 phút vì hai job đầu chạy song song.

Do đó, tổng duration job lớn hơn duration pipeline chưa phải bằng chứng dữ liệu sai. Lỗi sẽ rõ hơn nếu cùng một job có mốc kết thúc trước mốc bắt đầu, hoặc một lần retry bị gán thời điểm bắt đầu của lần đầu tiên. Cần kiểm tra đồng hồ, múi giờ, đơn vị và quan hệ thực thi trước khi tính toán chỉ số tổng hợp.

Cũng không thể từ 12 phút tổng job suy ra chính xác chi phí runner. Còn thiếu loại runner, tài nguyên được cấp, thời gian được nhà cung cấp tính phí và những công việc không nằm trong tập dữ liệu. Ở bước thu thập này, ưu tiên giữ đúng sự kiện và thời gian; mô hình chi phí có thể được xây sau trên dữ liệu đã giải thích được.

## 7. Thu thập retry mà vẫn giữ được lịch sử thất bại

Một lần chạy thất bại rồi chạy lại thành công là thông tin hữu ích: nhóm vừa có kết quả cuối đạt yêu cầu, vừa có bằng chứng quy trình chưa ổn định. Nếu chỉ lưu kết quả mới nhất theo commit, các thất bại trung gian biến mất và nhóm khó phân biệt cải thiện thật với việc chạy lại nhiều lần.

Hãy mô tả rõ loại lần chạy đang xử lý:

| Trường hợp | Điều cần thể hiện trong thiết kế thu thập |
| --- | --- |
| Chạy bình thường | Một thực thi với thành phần và khoảng thời gian của chính nó |
| Chạy lại toàn bộ | Một lần thử mới, giữ liên hệ với lần trước |
| Chạy lại một phần | Phân biệt các job được chạy lại với các job không chạy lại |
| Cập nhật tiến trình | Vẫn là cùng một thực thi, bổ sung trạng thái trước khi kết thúc |

Ví dụ lần thử A gồm `lint`, `unit-test` và `build-image`. `unit-test` lỗi nên `build-image` không chạy. Người dùng yêu cầu chỉ chạy lại phần lỗi, tạo lần thử B. Bản ghi B phải giúp người đọc nhận ra `lint` không được chạy lại, thay vì nhìn thấy một bản sao của job cũ rồi tưởng rằng cả quy trình đã được kiểm tra lần nữa.

Khi đối chiếu dữ liệu, ghi lại câu hỏi nghiệp vụ trước khi tổng hợp:

- Muốn biết số lần người dùng kích hoạt pipeline thì cần định nghĩa thế nào là một yêu cầu gốc.
- Muốn biết lượng công việc CI phải thực hiện thì các lần thử lại vẫn tiêu tốn công việc và cần được nhìn thấy.
- Muốn biết tỷ lệ đạt ngay lần đầu thì không thể dùng duy nhất trạng thái cuối sau retry.

Ba cách nhìn có thể cho các con số khác nhau mà không mâu thuẫn. Chúng trở nên khó giải thích khi dữ liệu đầu vào trộn lần thử, thiếu liên kết hoặc thay thế bản ghi cũ. Vì vậy, ở bước thu thập hãy giữ dữ liệu đủ rõ để người xây dashboard chọn mẫu số phù hợp sau này.

## 8. Thiết kế đường gửi dữ liệu có thể theo dõi

Với integration có sẵn, nhóm cần theo dõi quyền truy cập, repository được bật và các thông báo lỗi của integration. Với bộ gửi tự xây, cần thêm quan sát cho chính đường gửi sự kiện. Một job chạy xong và một sự kiện được Datadog nhận là hai mốc riêng; sự cố mạng giữa hai mốc không nên bị hiểu thành công việc CI thất bại.

Một kiến trúc thu thập tùy chỉnh có thể được thiết kế như sau:

```mermaid
flowchart LR
    A["Nguồn trạng thái trong CI"] --> B["Bộ ánh xạ sự kiện"]
    B --> C["Lưu chờ gửi khi cần"]
    C --> D["API CI Visibility"]
    D --> E["Kiểm tra thực thi trong Datadog"]
    A --> F["URL và kết luận tại CI"]
    F -. "đối chiếu" .-> E
```

Đây là phương án thiết kế cho hệ thống tự xây, không phải mô tả rằng Datadog tự cung cấp hàng đợi trong sơ đồ. Khi có nhu cầu lưu chờ gửi, nhóm phải xác định thành phần nào sở hữu nó, dữ liệu tồn tại bao lâu và giới hạn tiếp nhận sự kiện của API. Không để sự kiện cũ nằm vô hạn rồi giả định có thể gửi bù mọi lúc.

### 8.1. Giữ kết luận công việc độc lập với kết quả gửi

Một record phục vụ vận hành bộ gửi có thể ghi các thông tin sau, với tên trường nội bộ do nhóm tự chọn:

```text
execution_key: build-702-attempt-1
component: unit-test
ci_result: error
collection_result: retry_pending
last_http_status: 503
source_url: URL của job tại CI
```

Record này nói rằng công việc CI đã thất bại và việc chuyển dữ liệu cũng chưa hoàn tất. Nó không phải payload CI Visibility. Khi HTTP nhận lại thành công, bộ gửi cập nhật kết quả chuyển dữ liệu; kết quả `unit-test` vẫn là lỗi theo nguồn CI.

Ở chiều ngược lại, nếu test thành công nhưng gửi telemetry gặp lỗi, bộ gửi cần để lại bằng chứng thu thập thiếu. Có chặn pipeline khi thu thập lỗi hay không là chính sách mà nhóm phải xác định rõ. Tránh vô tình thay exit code của công việc bằng exit code của một lệnh gửi chạy sau nó, vì như vậy người đọc không biết pipeline đang phản ánh chất lượng mã hay lỗi quan sát.

### 8.2. Chú ý hủy, timeout và runner bị mất

Một bước “gửi kết quả ở cuối job” chỉ có cơ hội chạy khi môi trường đó còn hoạt động. Runner bị dừng đột ngột có thể làm cả công việc lẫn bước gửi cuối không chạy hết. Thiết kế cần dựa vào nguồn có thể xác nhận kết luận, chẳng hạn sự kiện từ hệ thống điều phối CI, hoặc cơ chế đối chiếu sau đó với trạng thái nguồn.

Nếu chỉ có dữ liệu ở runner, hãy ghi rõ giới hạn đó trong tiêu chí thu thập. Không điền `success` khi không có lỗi được báo về, cũng không điền `error` chỉ vì bộ gửi mất kết nối. “Thiếu kết luận” là vấn đề dữ liệu cần điều tra riêng.

Với integration hỗ trợ running pipelines, sự kiện trạng thái của nhà cung cấp có thể bị thiếu và một thực thi đã kết thúc vẫn còn xuất hiện như đang chạy. Khi gặp tình huống đó, kiểm tra nguồn CI và đường sự kiện trước khi kết luận pipeline treo. [Giới hạn running pipelines và xử lý sự cố](https://docs.datadoghq.com/cicd/troubleshooting/pipelines/).

### 8.3. Chọn thuộc tính theo nhu cầu điều tra

Nên giữ một tập thuộc tính giải thích được: team sở hữu, repository, pipeline, nhánh hoặc tag Git, commit, loại runner, biến thể công việc và URL nguồn. Giá trị động như ID thực thi có vai trò truy vết; không cần biến mọi ID thành nhãn dùng để gom nhóm trên dashboard.

Không đưa toàn bộ biến môi trường CI vào tags hoặc parameters. Chọn các giá trị có ý nghĩa cho câu hỏi điều tra, như phiên bản JDK hay nhóm runner. Token, khóa truy cập và nội dung bí mật không phải ngữ cảnh phân tích. Với nhiều repository, một quy ước chung về tên team và loại runner sẽ giúp nhóm so sánh dữ liệu mà không phải đoán các cách viết khác nhau.

Log, metrics runner và chi tiết kiểm thử là các lớp dữ liệu bổ sung. Việc đã nhìn thấy pipeline không tự chứng minh các lớp đó được thu thập. Khi mở rộng, xác định riêng câu hỏi cần giải đáp, phạm vi nguồn và cách liên kết về cùng job; sau đó kiểm tra dữ liệu đã nhận thay vì bật mọi nguồn cùng lúc.

## 9. Kiểm chứng một lần chạy trong Datadog

Một phép kiểm chứng tốt bắt đầu bằng lần chạy đã biết ở hệ thống CI. Ghi lại repository, nhánh, commit, ID/lần thử, URL và một khoảng thời gian đủ bao phủ lần chạy đó. Các giá trị này giúp tìm đúng sự kiện và tránh dùng một lần chạy khác có cùng tên để kết luận integration đã hoạt động.

### 9.1. Tìm ở đúng màn hình và cấp độ

CI Visibility Explorer cung cấp các mức Pipeline, Stage, Job, Step và Command. Có thể chọn mức, lọc theo thuộc tính rồi mở thực thi để xem trace. Các đồ thị cũng phụ thuộc mức đang chọn; số job không phải số pipeline. [CI Visibility Explorer](https://docs.datadoghq.com/continuous_integration/explorer/).

Quy trình kiểm tra cho `checkout-ci`:

1. Chọn đúng Datadog organization và khoảng thời gian của lần chạy mẫu.
2. Vào phần thực thi CI, chọn cấp Pipeline rồi lọc theo provider, repository hoặc tên pipeline có trong dữ liệu.
3. Đối chiếu ID/lần thử, commit và URL nguồn trước khi đọc kết quả.
4. Mở chi tiết, xem các job và stage thực tế mà provider hỗ trợ.
5. So sánh trạng thái, thứ tự thời gian và các khoảng song song với trang CI.
6. Nếu cần xem tập job độc lập, chuyển sang cấp Job và kiểm tra bộ lọc vẫn đúng phạm vi.

Dùng facets có sẵn trong giao diện giúp biết tên thuộc tính thực tế thay vì đoán tên field. Datadog không yêu cầu tạo facet cho mọi thuộc tính mới có thể tìm kiếm; facet chủ yếu hỗ trợ thao tác và phân tích thuận tiện hơn. [Pipeline Execution Facets](https://docs.datadoghq.com/continuous_integration/explorer/facets/).

### 9.2. Phân biệt danh sách pipeline với danh sách thực thi

Trang CI Pipeline List hiển thị thống kê tổng hợp trên nhánh mặc định của repository, cùng kết quả lần chạy gần nhất trong phạm vi tương ứng; pipeline không có thông tin Git cũng có thể xuất hiện. Vì vậy, một lần chạy ở nhánh tính năng cần được tìm trong tập thực thi với bộ lọc phù hợp. Không thấy nó trên danh sách tổng hợp chưa đủ để kết luận bị mất dữ liệu. [Tìm kiếm và quản lý pipeline](https://docs.datadoghq.com/continuous_integration/search/).

Ví dụ người học chạy `feature/coupon`, mở trang tổng quan và chỉ thấy hoạt động của `main`. Hành động cần làm tiếp là kiểm tra Executions với đúng thời gian và nhánh, không lập tức cấp lại khóa hoặc gửi lại toàn bộ dữ liệu.

### 9.3. Chốt bằng đối chiếu thành phần

Một lần chạy mẫu chỉ được coi là đã quan sát đúng khi người kiểm tra có thể giải thích các thành phần cần thiết. Trong ví dụ có stage, `verify` phải chứa các job kiểm tra tương ứng. Với GitHub Actions, không có stage là điều phù hợp với mô hình, trong khi thiếu một job đã thực thi lại cần điều tra.

Không chỉ kiểm tra tổng số dòng. Hai job bị gộp chung ID vẫn có thể tạo một con số nhìn gần đúng. Bằng chứng tốt hơn gồm URL đúng, danh tính đúng, mỗi biến thể job có thực thi riêng và timestamp khớp với câu chuyện tại CI.

## 10. Bài thực hành: đối chiếu các kết quả khác nhau

Trong repository thực hành do bạn quản lý, chọn một pipeline nhỏ, có công việc kiểm tra và công việc đóng gói. Dùng integration phù hợp hoặc bộ gửi đã được thiết kế theo API; không thực hiện hai cách để tạo cùng một pipeline mà chưa định nghĩa cách nhận diện nguồn.

Chuẩn bị trước bảng dự kiến. Các tình huống nên thực hiện trong phạm vi thực hành, với thao tác thất bại hoặc hủy có chủ đích và không publish artifact ra môi trường vận hành:

| Tình huống | Dữ liệu nguồn cần ghi | Điều cần kiểm tra trong Datadog |
| --- | --- | --- |
| Lần chạy thành công | ID, thời gian và URL | Pipeline cùng các job dự kiến, kết quả và thời gian khớp |
| Một kiểm tra thất bại | Job lỗi và kết luận pipeline | Giữ đúng lỗi ở cấp job, thấy kết luận cha theo chính sách CI |
| Một job bị bỏ qua theo điều kiện | Điều kiện nhánh hoặc phụ thuộc | Phân biệt bỏ qua với thực thi thành công; kiểm tra cách provider biểu diễn |
| Hủy một lần chạy | Ai hoặc cơ chế nào hủy, mốc hủy | Không biến phần chưa chạy thành lỗi test |
| Chạy lại phần lỗi | Lần thử gốc và lần thử mới | Không trộn thời gian, ID hoặc kết quả giữa hai lần thử |
| Hai biến thể matrix | Cấu hình và ID từng job | Tìm được biến thể cụ thể khi một biến thể có lỗi |

Với mỗi tình huống, lưu một bản đối chiếu ngắn trong ghi chép thực hành của bạn:

```text
Nguồn CI:          URL, ID và lần thử
Ngữ cảnh mã:       repository, nhánh/tag, commit
Thành phần dự kiến: những job chạy, những job bỏ qua
Kết quả nguồn:     kết luận pipeline và job cần điều tra
Quan sát Datadog:  thực thi tìm thấy, quan hệ, thời gian, kết quả
Chênh lệch:        không có / mô tả điều chưa giải thích được
```

Không cần số liệu lớn để xác nhận mô hình ban đầu. Một tập nhỏ có kết quả đã biết giúp phát hiện sai quan hệ hoặc sai trạng thái rõ hơn hàng nghìn bản ghi chỉ được kiểm tra bằng biểu đồ tổng. Khi các trường hợp cơ bản đã khớp, mới mở rộng sang nhiều repository và biến thể.

Kết quả thực hành cần cho phép một người khác mở đúng lần chạy từ bản ghi Datadog, tìm đúng job và giải thích được vì sao pipeline có kết quả đó. Một ảnh chụp biểu đồ có dữ liệu nhưng thiếu ID nguồn chưa đủ để làm việc này.

## 11. Xử lý chênh lệch theo lớp

Khi dữ liệu chưa khớp, khoanh vùng từ phạm vi tìm kiếm đến nguồn và bộ ánh xạ. Tránh thay đồng thời quyền truy cập, tên pipeline, ID và timestamp vì sẽ khó biết thay đổi nào giải quyết vấn đề.

| Hiện tượng | Bước kiểm tra đầu tiên | Hướng điều tra tiếp |
| --- | --- | --- |
| Không thấy lần chạy | Organization, thời gian, nhánh và cấp tìm kiếm | Integration đã bật cho đúng repository; nguồn có phát sinh thực thi hay chưa |
| Có pipeline nhưng thiếu job | Job có thực sự chạy không, provider hỗ trợ mức nào | Quan hệ ID, tên pipeline cha/con và sự kiện thành phần |
| Hai lần thử có vẻ là một | Danh tính từng lần thử trong nguồn | Bộ ánh xạ có dùng lại ID cho các thực thi khác nhau không |
| Thời gian dài bất thường | So sánh các mốc ở CI | Có cộng hàng đợi vào thời gian chạy, nhầm đơn vị hoặc ghép hai lần thử không |
| Pipeline xanh nhưng có job đỏ | Chính sách cho phép lỗi và kết luận tại CI | Dữ liệu có giữ đúng từng cấp hay bị bộ gửi tự tổng hợp lại |
| Datadog còn Running sau khi CI xong | Kết luận nguồn và sự kiện cuối | Lỗi gửi, thiếu sự kiện hoặc ID cuối không khớp ID tiến trình |
| Thấy hai pipeline cho cùng lần thử | URL, ID và nguồn thu thập | Có hai đường tạo dữ liệu hoặc ánh xạ danh tính khác nhau không |
| Không có log của job | Nguồn log và cấu hình thu thập riêng | Kiểm tra liên kết log với đúng thực thi sau khi xác nhận log đã nhận |

Một chi tiết được Datadog nêu trong hướng dẫn xử lý sự cố là tên pipeline không đồng nhất giữa cha và thành phần có thể khiến stage/job không xuất hiện ở bảng tổng hợp. Một provider không hỗ trợ pipeline đang chạy cũng có thể đưa dữ liệu thành phần đến trước khi thực thi cha hoàn tất. [Xử lý thiếu pipeline, stage và job](https://docs.datadoghq.com/cicd/troubleshooting/pipelines/).

Sau khi tìm được nguyên nhân, dùng một lần chạy có kết quả biết trước để xác nhận phần sửa ánh xạ hoặc cấu hình. Nếu vẫn có chênh lệch chưa giải thích được, ghi rõ trường hợp đó trong phạm vi thu thập thay vì dùng dashboard để che đi phần thiếu.

## 12. Tiêu chí hoàn tất việc thiết lập thu thập

Một đường thu thập có thể được bàn giao khi nhóm đã xác nhận các điểm sau trong phạm vi provider và pipeline đã chọn:

- Tên pipeline ổn định; mỗi lần thực thi và lần thử có danh tính phân biệt được.
- Repository, nhánh hoặc tag Git, commit và URL nguồn đủ để đối chiếu.
- Quan hệ pipeline với stage, job, step đúng với cấu trúc thực tế và mức hỗ trợ của integration.
- Trạng thái thành công, thất bại, bị hủy và bỏ qua được hiểu theo nguồn; trường hợp thiếu dữ liệu không bị tự chuyển thành kết quả.
- Mốc chạy, thời gian chờ và các công việc song song có thể giải thích được.
- Retry giữ được lịch sử và không sao chép công việc cũ thành công việc mới.
- Có người sở hữu cấu hình và có cách phát hiện sự cố trên đường thu thập.

Từ dữ liệu này, nhóm có thể tiếp tục xây dashboard về độ trễ CI, điều tra job không ổn định hoặc liên kết sang log và tài nguyên runner. Giá trị của các bước sau phụ thuộc vào việc lần chạy ban đầu đã được ghi đúng danh tính, thời gian và kết luận của chính nó.
