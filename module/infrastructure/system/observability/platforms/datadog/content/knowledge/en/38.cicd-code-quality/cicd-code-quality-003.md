# Tích hợp GitHub Actions hoặc nền tảng CI được hỗ trợ

Khi một pipeline chậm hoặc thất bại, người vận hành cần biết lần chạy nào bị ảnh hưởng, job nào có vấn đề và sự thay đổi bắt đầu từ đâu. Mở từng trang của nền tảng CI có thể giải quyết một lần điều tra; tích hợp CI với Datadog giúp đặt các lần chạy vào cùng một ngữ cảnh quan sát.

Bài học này dùng GitHub Actions làm luồng thực hành chính. Sau đó, bài trình bày cách áp dụng cùng quy trình xác minh cho GitLab hoặc Jenkins. Mục tiêu là thu được dữ liệu pipeline có thể đối chiếu với nguồn CI, hiểu phạm vi quyền và biết phần quan sát nào còn cần cấu hình thêm.

CI Visibility cung cấp góc nhìn về kết quả, hiệu năng và độ tin cậy của pipeline. Mức hỗ trợ phụ thuộc provider và tính năng; cần đọc compatibility matrix của nguồn đang dùng thay vì giả định mọi nền tảng có cùng độ chi tiết. [Continuous Integration Visibility](https://docs.datadoghq.com/continuous_integration/).

## 1. Xác định điều cần quan sát trước khi bật tích hợp

Một mục tiêu ban đầu phù hợp:

> Với repository thử nghiệm, tìm được một lần workflow thành công và một lần thất bại trong Datadog, đối chiếu đúng commit, branch, job và liên kết về nền tảng CI.

Mục tiêu này cụ thể hơn “đã kết nối GitHub”. Một tài khoản đã xuất hiện trong integration nhưng chưa có pipeline đúng phạm vi vẫn chưa đáp ứng nhu cầu quan sát.

Lập bảng ngữ cảnh cho lần tích hợp:

| Thành phần | Ví dụ học tập |
| --- | --- |
| Nền tảng | GitHub Actions |
| Tài khoản hoặc tổ chức | Tổ chức thử nghiệm được phép dùng |
| Repository | `checkout-ci-lab` |
| Workflow | `Datadog integration smoke` |
| Branch mặc định | Tên thực tế của repository |
| Nhánh thử nghiệm | Theo quy trình của đội |
| Runner | Runner đã được phép sử dụng |
| Datadog organization/site | Tổ chức và vùng dữ liệu đích |
| Người sở hữu | Team quản lý repository và pipeline |
| Kết quả cần xác minh | Run, job, trạng thái, thời gian, metadata |

Các tên ở trên là ví dụ, không phải tài nguyên cần tạo ngoài phạm vi bài học. Khi thực hành, chọn repository và runner có sẵn hoặc được phép thiết lập.

Nếu repository đang có workflow quan trọng, có thể dùng một run đã biết thay cho tạo workflow thử. Điều cốt yếu là có một nguồn đối chiếu rõ ràng.

## 2. Phân biệt các lớp dữ liệu của CI/CD

Một job tên `test` thất bại chưa có nghĩa Datadog đã biết test case nào lỗi. Một pipeline thành công cũng chưa có nghĩa artifact đã được triển khai lên production.

| Lớp dữ liệu | Câu hỏi được trả lời |
| --- | --- |
| Pipeline/workflow execution | Luồng chạy nào thành công, thất bại hoặc bị hủy? |
| Job/step theo mức hỗ trợ | Phần nào mất thời gian hoặc không hoàn tất? |
| Job logs | Lệnh và công cụ đã ghi điều gì? |
| Test-level data | Test suite hoặc test case nào có kết quả gì? |
| Code analysis | Công cụ phân tích phát hiện vấn đề nào trong mã? |
| Artifact/deployment | Thành phần nào được tạo và đã được triển khai ở đâu? |
| Runtime telemetry | Service thực tế có lỗi hoặc độ trễ như thế nào? |

Đây là các lớp cần phân biệt về mặt vận hành. Một integration có thể hỗ trợ nhiều lớp, nhưng bật một lớp không tự chứng minh mọi lớp khác đã hoàn tất cấu hình.

Test Optimization có hướng dẫn setup theo ngôn ngữ, JUnit XML và các tình huống như chạy tests trong container. Nếu cần dữ liệu test chi tiết, thực hiện luồng setup tương ứng với test framework và môi trường. [Language Setup for Test Optimization](https://docs.datadoghq.com/tests/setup/).

Trong lần tích hợp đầu, hãy làm pipeline data rõ trước. Sau đó mới bổ sung test instrumentation, log storage hoặc phân tích mã theo câu hỏi cụ thể. Cách tiến từng lớp giúp xác định lỗi nằm ở đường thu thập nào.

## 3. Hiểu đường đi của dữ liệu GitHub Actions

Sơ đồ khái niệm:

```mermaid
flowchart LR
    R[Repository và workflow] --> E[Lần chạy GitHub Actions]
    A[GitHub App đã cài đặt] --> G[Phạm vi repository và quyền]
    E --> I[Tích hợp CI]
    G --> I
    I --> D[Datadog CI pipeline data]
    D --> X[Đối chiếu run và jobs]
    X --> S[Liên kết về nguồn GitHub]
```

GitHub App và pipeline workflow có vai trò khác nhau. App là phần kết nối giữa hai hệ thống theo quyền được cấp. Workflow là cấu hình công việc mà GitHub Actions thực thi.

Do đó, khi không thấy dữ liệu, cần kiểm tra cả hai:

- Workflow có thực sự tạo một run ở GitHub không?
- Repository đó có nằm trong phạm vi integration đã bật không?

Không bắt đầu bằng cách thêm một bước upload tùy ý vào mọi job khi chưa biết đường tích hợp chính thức đã hoạt động hay chưa. Hai đường gửi song song có thể làm việc truy vết khó hơn nếu không hiểu chúng thu thập những dữ liệu gì.

## 4. Chuẩn bị quyền và phạm vi repository

Khi cài GitHub App, GitHub hiển thị permissions được yêu cầu và cho phép chọn repository mà app được truy cập khi app yêu cầu repository permissions. Việc cài trên organization phụ thuộc quyền và chính sách của organization. [Installing a GitHub App](https://docs.github.com/en/apps/using-github-apps/installing-a-github-app-from-a-third-party).

Với một lần triển khai thử, chọn repository có phạm vi nhỏ giúp kiểm tra được dữ liệu và cách quản lý quyền trước khi mở rộng.

Bảng trách nhiệm:

| Công việc | Cần xác định ai thực hiện |
| --- | --- |
| Cấu hình integration trong Datadog | Người có quyền đối với integration và sản phẩm liên quan |
| Tạo/cài GitHub App | Người có quyền phù hợp trên tài khoản hoặc organization |
| Chọn repository | Người chịu trách nhiệm phạm vi installation |
| Sửa workflow thử nghiệm | Người có quyền thay đổi repository theo quy trình |
| Chạy workflow | Người có quyền chạy theo chính sách CI |
| Đọc dữ liệu trong Datadog | Nhóm cần dùng dữ liệu để điều tra |

Quyền của người xem Datadog không đồng nghĩa họ có quyền sửa repository. Ngược lại, một developer có thể chạy workflow nhưng không có quyền cài app trên organization.

Nếu giao diện yêu cầu organization owner xử lý installation, ghi lại đúng bước đang chờ và repository cần được cấp. Không giải quyết bằng cách chuyển sang một repository khác rồi tuyên bố repository ban đầu đã tích hợp.

## 5. Thiết lập GitHub Actions trong Datadog

Theo luồng chính thức:

1. Mở GitHub integration tile trong Datadog.
2. Chọn tạo GitHub App hoặc dùng app phù hợp đã có.
3. Chọn tài khoản/organization và tính năng cần dùng.
4. Cấp `Actions: Read Only`, hoàn tất tạo và cài app trên GitHub.
5. Vào Software Delivery → CI/CD Optimization → Add a Pipeline Provider → GitHub.
6. Chọn Enable Account, bật CI Visibility cho account hoặc repository được chọn.

Giao diện cũ dùng tên CI Visibility. [GitHub Actions Setup](https://docs.datadoghq.com/continuous_integration/pipelines/github/).

Sau khi hoàn tất, ghi một hồ sơ cấu hình ngắn:

```text
Datadog organization/site:
GitHub account/organization:
GitHub App installation:
Repository được chọn:
Thời điểm bật:
Người/nhóm sở hữu:
Mục tiêu kiểm tra:
```

Không ghi private key, token hoặc secret vào hồ sơ này.

Hai điều cần xác nhận độc lập:

| Tại GitHub | Tại Datadog |
| --- | --- |
| App đã được cài vào đúng tài khoản và repository | CI Visibility đã bật cho đúng account/repository |
| Permissions phản ánh cấu hình đã chọn | Đang xem đúng organization/site |
| Workflow có run để đối chiếu | Cửa sổ thời gian chứa run đó |

“App đã cài” và “repository đã được bật quan sát” là hai phần của quy trình. Kiểm tra từng phần giúp tìm lỗi nhanh hơn việc tháo và cài lại toàn bộ integration.

## 6. Giữ credentials đúng nơi sử dụng

Trong bài thực hành, không cần tự tạo một bước gửi API tới Datadog chỉ để làm workflow có vẻ đã được instrument. Luồng ở trên sử dụng GitHub App cho phần tích hợp pipeline.

Nếu bổ sung một công cụ upload, test instrumentation hoặc nền tảng khác, hãy xác định credentials riêng của công cụ đó. Không sao chép cấu hình xác thực từ provider này sang provider khác.

Phân biệt các loại giá trị:

| Giá trị | Vai trò |
| --- | --- |
| GitHub App permissions | Quyền integration truy cập tài nguyên GitHub |
| GitHub App installation scope | Repository mà installation được phép dùng |
| `GITHUB_TOKEN` của job | Quyền của job khi làm việc với GitHub |
| Datadog API key nếu một luồng cụ thể cần | Xác thực gửi dữ liệu theo công cụ và cấu hình |
| Datadog site | Vùng đích của dữ liệu |
| Metadata như branch/commit | Ngữ cảnh để nhận diện lần chạy |

Một thay đổi ở `permissions` trong YAML workflow điều chỉnh quyền token của workflow, không tự thay permissions của GitHub App đã cài. Khi điều tra lỗi quyền, xác định đúng lớp trước khi sửa.

Không in secret bằng lệnh shell để “kiểm tra đã nhận biến chưa”. Kiểm tra sự hiện diện và lỗi xác thực theo công cụ, giữ giá trị bí mật trong cơ chế secret phù hợp.

## 7. Tạo workflow thử nghiệm nhỏ, có kết quả dự đoán được

Nếu cần một workflow riêng trong repository học tập, ví dụ sau tạo hai jobs và có thể chủ động cho job thứ hai thất bại:

```yaml
name: Datadog integration smoke

on:
  workflow_dispatch:
    inputs:
      simulate_failure:
        description: "Create an intentional failure for integration validation"
        required: true
        type: boolean
        default: false

permissions: {}

jobs:
  prepare:
    name: Prepare integration sample
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - name: Write a sample marker
        shell: bash
        run: |
          printf '%s\n' 'CI integration sample started'

  verify:
    name: Verify integration sample
    needs: prepare
    runs-on: ubuntu-latest
    timeout-minutes: 5
    env:
      SIMULATE_FAILURE: ${{ inputs.simulate_failure }}
    steps:
      - name: Produce the selected result
        shell: bash
        run: |
          if [ "$SIMULATE_FAILURE" = "true" ]; then
            printf '%s\n' 'Intentional integration sample failure' >&2
            exit 1
          fi
          printf '%s\n' 'Integration sample completed successfully'
```

Workflow này không checkout mã, không build ứng dụng và không triển khai. Kết quả của nó chỉ phục vụ kiểm tra luồng quan sát pipeline.

Đặt trong `.github/workflows/` theo cách quản lý thay đổi của repository. Với `workflow_dispatch`, workflow file cần có trên default branch để nhận trigger thủ công. `inputs` hỗ trợ boolean; `needs` xác định phụ thuộc giữa jobs và `permissions` điều chỉnh quyền `GITHUB_TOKEN`. [GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

Trong ví dụ, `permissions: {}` phù hợp vì không có bước gọi GitHub API hay checkout mã. Với workflow thật, cấp quyền đúng các thao tác mà pipeline cần; không áp dụng máy móc giá trị này cho mọi workflow.

Nếu chính sách tổ chức không cho dùng `ubuntu-latest`, dùng runner được đội cho phép và shell tương thích. Ghi runner thực tế vào kết quả thực hành để tránh so hiệu năng giữa các loại máy mà không biết.

## 8. Chạy thành công rồi đối chiếu từ nguồn

Chạy workflow với `simulate_failure=false`. Tại GitHub, ghi:

```text
Repository:
Workflow name:
Run URL:
Run ID:
Run attempt nếu có:
Branch/ref:
Commit SHA:
Trạng thái cuối:
Thời gian bắt đầu/kết thúc:
Kết quả từng job:
```

Sau đó mở Datadog trong đúng cửa sổ thời gian và tìm execution tương ứng. Dùng repository, workflow và commit để thu hẹp. Chọn trường/facet thực sự có trong giao diện thay vì tự đoán query path.

Một bảng đối chiếu:

| Nội dung | Giá trị ở GitHub | Giá trị ở Datadog | Kết quả |
| --- | --- | --- | --- |
| Repository | Theo run nguồn | Theo execution | Khớp/không khớp |
| Workflow | Tên mẫu | Pipeline tương ứng | Khớp/không khớp |
| Commit | SHA cụ thể | Metadata Git | Khớp/thiếu |
| Branch/ref | Theo nguồn | Metadata tương ứng | Khớp/thiếu |
| Kết quả | Success | Theo dữ liệu thu được | Giải thích nếu khác |
| Jobs | Prepare, Verify | Các phần thực thi quan sát được | Đối chiếu phạm vi hỗ trợ |
| Link nguồn | URL run | Link CI provider | Mở đúng run |

Đừng kết luận tích hợp đã đúng chỉ vì có một pipeline cùng tên. Hai repository có thể dùng cùng tên workflow; một workflow có thể có nhiều run cùng ngày.

## 9. Dùng đúng trang để tìm lần chạy

Pipeline List hiển thị thống kê theo default branch. Execution list và các bộ lọc theo branch/time range dùng để tìm các lần chạy cụ thể; execution view cung cấp flame graph hoặc span list và liên kết về CI provider. [Search and Manage CI Pipelines](https://docs.datadoghq.com/continuous_integration/search/).

Vì vậy, nếu test trên feature branch không xuất hiện trong danh sách tổng hợp, trước tiên tìm execution bằng branch và thời gian phù hợp. Không dùng một trang tổng hợp có phạm vi khác để kết luận ingest bị lỗi.

Khi tìm thấy execution:

1. Đối chiếu metadata với run nguồn.
2. Xem cấu trúc jobs.
3. Đọc thời gian và trạng thái từng phần.
4. Mở link về provider để xác nhận đúng đối tượng.
5. Ghi phần nào chưa có dữ liệu.

Mục tiêu là chứng minh đường liên kết giữa hai hệ thống hoạt động. Phân tích xu hướng pipeline cần nhiều lần chạy và mẫu so sánh phù hợp, thực hiện sau khi bước này rõ ràng.

## 10. Tạo một thất bại có chủ đích để kiểm tra trạng thái

Chạy workflow mẫu với `simulate_failure=true` trong repository thử nghiệm. Kết quả dự kiến:

```text
Prepare integration sample: thành công.
Verify integration sample: thất bại ở bước Produce the selected result.
Workflow: thất bại theo cấu hình mẫu.
```

Trong Datadog, kiểm tra execution này khác với lần thành công, có đúng commit/ref và có thể mở lại nguồn GitHub.

Một câu ghi nhận:

> Run thử nghiệm có lỗi chủ đích được đối chiếu với đúng execution trong Datadog. Job Verify thất bại đúng vị trí dự kiến. Chưa đánh giá độ bao phủ test case hoặc log storage.

Bài kiểm tra này xác nhận trạng thái thất bại được quan sát. Nó không chứng minh Datadog đã hiểu toàn bộ nguyên nhân lỗi của mọi job thật.

Không thêm `continue-on-error` hoặc một lệnh luôn `exit 0` chỉ để pipeline thử trông xanh. Những thay đổi đó có thể khiến ý nghĩa trạng thái khác với kỳ vọng của phép kiểm tra.

Nếu workflow thật có cơ chế xử lý lỗi riêng, ghi rõ lỗi ở step có làm job/pipeline thất bại hay không. Lỗi log và trạng thái pipeline có thể không đồng nhất theo thiết kế.

## 11. Phân biệt run mới, rerun và một phần được chạy lại

Sau một thất bại, có thể tạo run mới hoặc chạy lại theo tính năng provider. Khi đối chiếu, không dùng mỗi commit SHA làm định danh duy nhất.

Cùng commit có thể có:

- Nhiều workflow khác nhau.
- Nhiều run của cùng workflow.
- Nhiều attempt.
- Một phần jobs được chạy lại.
- Thời gian chờ và điều kiện môi trường khác nhau.

Mẫu ghi:

```text
Commit: một SHA đã xác định
Workflow: Datadog integration smoke
Run nguồn: URL cụ thể
Attempt hoặc execution: giá trị thực tế nếu provider hiển thị
Phạm vi chạy lại: toàn bộ hay một phần theo thao tác đã chọn
Kết quả cuối: theo run/attempt đang xem
```

Không gộp một job thành công ở attempt sau với thời gian của attempt trước rồi gọi đó là một lần chạy duy nhất.

Nếu dữ liệu biểu diễn retry khác cách người đọc mong đợi, dùng link nguồn và metadata để giải thích trước khi sửa integration. Quy tắc phân tích failure rate cần quyết định rõ đơn vị đếm: lần chạy ban đầu, tất cả attempts hay kết quả cuối của một ý định build.

## 12. Đọc thời gian pipeline theo câu hỏi vận hành

Sau khi dữ liệu đúng run, có thể hỏi vì sao thời gian tăng. Phân biệt:

| Thành phần thời gian | Câu hỏi |
| --- | --- |
| Chờ tài nguyên chạy | Runner có sẵn hay công việc phải xếp hàng? |
| Thực thi job | Lệnh hoặc công cụ có chậm hơn không? |
| Chờ điều kiện thủ công | Quy trình có đang đợi người quyết định? |
| Phụ thuộc giữa jobs | Job nào làm phần sau chưa bắt đầu được? |
| Retry | Thời gian tăng vì phải chạy lại hay do một lần chạy chậm? |

Provider và integration quyết định những thành phần nào được cung cấp. Không tự gọi một khoảng trống trên biểu đồ là “CPU chậm” khi nó có thể là thời gian chờ.

Một ví dụ suy luận:

```text
Baseline:
Workflow hoàn tất khoảng 8 phút.
Job test chạy khoảng 5 phút.

Sau thay đổi:
Workflow hoàn tất khoảng 18 phút.
Job test vẫn chạy khoảng 5 phút.
Khoảng chờ trước khi jobs bắt đầu tăng đáng kể.
```

Dữ liệu này ưu tiên giả thuyết về khả năng cấp runner hoặc điều phối. Nó chưa ủng hộ việc sửa test code chỉ để giảm thời gian thực thi.

Ngược lại, nếu thời gian chờ ổn định nhưng một job test tăng từ 5 lên 14 phút, cần xem workload, cache, dependency và tài nguyên của job đó.

So sánh các run cùng loại: branch, trigger, runner, matrix và cấu hình tương đối phù hợp. Một nightly full build không phải baseline trực tiếp của pull request chạy tập kiểm tra rút gọn.

## 13. Bổ sung logs theo nhu cầu điều tra

Nếu Logs Storage đã bật cho provider, log liên quan có thể xem ở tab Logs của pipeline execution. [Pipeline logs](https://docs.datadoghq.com/continuous_integration/search/).

Với GitHub Actions, bật Logs Storage trong CI/CD Repository settings theo phạm vi cần dùng; logs được lưu ở Log Management và tính phí riêng. [GitHub Actions Logs Storage](https://docs.datadoghq.com/continuous_integration/pipelines/github/#logs-storage).

Trước khi mở rộng thu thập log, trả lời:

- Loại lỗi nào cần log để điều tra?
- Repository và jobs nào có giá trị quan sát cao?
- Có nội dung nhạy cảm hoặc payload lớn trong output không?
- Nhóm nào cần đọc log?
- Retention và cách lưu có phù hợp nhu cầu không?

Với workflow mẫu, chuỗi `Intentional integration sample failure` là dấu nhận diện do bài học tự tạo. Nếu log storage đã được cấu hình, có thể dùng nó để xác minh đúng job log. Nếu chưa bật, mở log ở provider vẫn giúp đối chiếu kết quả; không gọi việc thiếu tab log là thất bại của toàn bộ pipeline integration.

Phân biệt hai kết quả:

```text
Pipeline status và metadata đã được thu thập.
Job log đã được lưu và liên kết.
```

Một kết quả có thể đạt khi kết quả còn lại chưa được thiết lập.

Không sao chép toàn bộ log thất bại vào một tag hoặc field tự do để thay log storage. Điều đó làm dữ liệu khó quản lý và có thể đưa nội dung không phù hợp vào nơi không dành cho nó.

## 14. Bổ sung thông tin hạ tầng runner khi cần

Nếu câu hỏi là “runner có thiếu tài nguyên không?”, dữ liệu pipeline cần được nối tới hạ tầng phù hợp. Với GitHub Actions, tài liệu hướng dẫn dùng Agent trên host chạy job và cấu hình tương quan phù hợp loại runner. [Infrastructure correlation](https://docs.datadoghq.com/continuous_integration/pipelines/github/#correlate-infrastructure-metrics-to-jobs).

Đừng xem dữ liệu của máy cài Agent ở một nơi khác rồi cho rằng nó thuộc runner đang chạy job.

Agent có thể thu thập các nhóm metrics hệ thống như CPU, memory, disk và network theo nền tảng. [Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/).

Khi đối chiếu, cần có:

| Thông tin | Vì sao cần |
| --- | --- |
| Job và thời gian thực thi | Giữ đúng cửa sổ |
| Runner hoặc host identity | Tránh gắn nhầm máy |
| Loại runner | Phân biệt hạ tầng do đội quản lý với môi trường khác |
| Khối lượng công việc đồng thời | Một host có thể chạy nhiều tác vụ |
| CPU/memory/IO phù hợp | Kiểm tra giả thuyết tài nguyên |
| Giới hạn container nếu có | Host còn trống không bảo đảm container còn tài nguyên |

Một spike CPU cùng thời gian job chậm là tín hiệu cần kiểm tra, chưa chứng minh CPU là nguyên nhân duy nhất. Cache miss, thay dependency hoặc thay loại runner cũng có thể ảnh hưởng.

Nếu job rất ngắn hoặc không có hạ tầng correlation, ghi rõ nguồn chưa đủ để kết luận. Bài smoke ở trên chủ yếu kiểm tra ingest và metadata; không phải phép benchmark runner.

## 15. Giữ metadata nhất quán để nối với service

Pipeline data có giá trị hơn khi có thể tìm theo đúng repository, branch, commit, workflow và chủ sở hữu.

Một mô hình ngữ cảnh do đội tự quy ước:

```text
Repository → nơi chứa mã
Workflow → quy trình build/test/release
Run → lần thực thi cụ thể
Artifact → sản phẩm được tạo ra
Deployment → lần đưa artifact vào môi trường
Service/version → thành phần thực tế đang chạy
```

Không rút gọn tất cả thành một tag `service`. Một repository có thể chứa nhiều service; một pipeline có thể tạo nhiều artifact; một artifact có thể được triển khai nhiều lần.

Trong hồ sơ triển khai, có thể giữ liên kết:

```text
Commit SHA → run URL → artifact ID/digest → deployment → runtime version
```

Đây là mô hình truy vết cần được xây từ dữ liệu thật, không phải tính năng tự động được bảo đảm chỉ vì đã bật CI Visibility.

Giả sử pipeline thành công tạo artifact A nhưng deployment dùng artifact B từ lần chạy trước. Quan sát pipeline A không giải thích trực tiếp hành vi runtime của B. Cần đối chiếu artifact và deployment trước khi quy lỗi vận hành cho commit mới nhất.

Với môi trường, phân biệt pipeline chạy trên hạ tầng CI với deployment nhắm tới production. Tag `env` của một integration có thể được dùng để phân biệt các CI instance hoặc môi trường thu thập. Không tự hiểu mọi `env:production` trên dữ liệu CI là bằng chứng code đã chạy ở production.

## 16. Khi dùng GitLab thay GitHub Actions

Với GitLab.com, tích hợp cấu hình tại Settings → Integrations → Datadog ở project hoặc group. Các giá trị gồm Active, Datadog site, API key và Enable CI Visibility; cấu hình cần theo phiên bản GitLab và phạm vi đang dùng. [GitLab Setup](https://docs.datadoghq.com/continuous_integration/pipelines/gitlab/).

Điểm khác với luồng GitHub của bài là đường cấu hình và credentials. Không tìm một GitHub App cho repository nằm trên GitLab.

Quy trình kiểm tra vẫn giữ nguyên:

1. Xác định project/group được chọn.
2. Chọn site đích và credentials phù hợp.
3. Bật đúng phần CI cần thu thập.
4. Lưu cấu hình theo hướng dẫn của phiên bản.
5. Chạy một pipeline đã biết kết quả.
6. Đối chiếu project, branch, commit, jobs và link nguồn.
7. Ghi rõ phần dữ liệu chưa được thiết lập.

Một bảng so sánh cho triển khai của đội:

| Câu hỏi | Giá trị cần ghi khi dùng GitLab |
| --- | --- |
| Phạm vi | Project hay group |
| Nguồn cấu hình | Integration được áp dụng ở đâu |
| Site | Vùng dữ liệu Datadog đích |
| Credentials | Cơ chế và chủ sở hữu, không ghi secret |
| Run đối chiếu | Pipeline URL cụ thể |
| Branch/commit | Theo pipeline nguồn |
| Tính năng bổ sung | Logs, test data hoặc runner correlation đã thiết lập đến đâu |

Không mặc định tất cả project trong group đã dùng cùng cấu hình hiệu lực. Khi một project có hành vi khác, đối chiếu cấu hình thực tế của project đó.

Nếu một biến pipeline không xuất hiện trong Datadog, kiểm tra loại pipeline và trường dữ liệu được provider cung cấp. Không đưa secret thành custom parameter chỉ để dễ tìm trong explorer.

## 17. Khi dùng Jenkins

Jenkins sử dụng Datadog Jenkins plugin cho CI Visibility ở cả chế độ Agentless và Agent-based. Agent cần khi muốn tương quan infrastructure metrics. Chọn cách cấu hình phù hợp với controller, workers và kết nối mạng. [Jenkins Setup](https://docs.datadoghq.com/continuous_integration/pipelines/jenkins/).

Một lộ trình thiết lập:

| Bước | Điều cần xác nhận |
| --- | --- |
| Kiểm tra tương thích | Jenkins, plugin và tính năng cần dùng |
| Chọn đường gửi | Agentless hoặc qua Agent theo hướng dẫn |
| Cấu hình credentials/site | Thuộc đúng tổ chức Datadog |
| Kiểm tra kết nối | Controller/plugin đến đích theo kiến trúc |
| Chọn pipeline thử | Build có tên và kết quả dễ đối chiếu |
| Đối chiếu execution | Pipeline, jobs/stages theo mô hình được hỗ trợ |
| Mở rộng | Thêm logs hoặc worker metrics có mục tiêu |

Đừng chỉ cài Agent rồi cho rằng plugin và cấu hình CI đã hoàn tất. Agent thu thập hạ tầng và integration pipeline là những phần cần được kiểm tra theo đường gửi thực tế.

Với Jenkins có nhiều worker, pipeline chạy ở worker A không nhất thiết phản ánh tài nguyên của controller. Đối chiếu node chạy job trước khi đọc CPU hoặc memory.

Nếu một controller quản lý nhiều nhóm, xác định ai sở hữu plugin, credentials và cấu hình toàn cục. Một thay đổi phục vụ một pipeline có thể ảnh hưởng nhiều nhóm nếu phạm vi cấu hình rộng.

Bắt đầu với pipeline thử hoặc luồng đã được phép quan sát. Khi cần thay plugin hoặc cấu hình controller dùng chung, áp dụng quy trình vận hành của hệ thống đó.

## 18. Chọn provider theo tính năng cần dùng

Không cần đổi nền tảng CI chỉ để theo một ví dụ của bài. Chọn provider đang dùng rồi kiểm tra các câu hỏi sau:

| Nhu cầu | Câu hỏi tương thích |
| --- | --- |
| Theo dõi run đang chạy | Provider có hỗ trợ trạng thái đang chạy không? |
| Xem mức job/step | Độ chi tiết được gửi là mức nào? |
| Đọc job log trong Datadog | Có Logs Storage và đã bật chưa? |
| Tương quan runner metrics | Cần Agent, hostname hay metadata nào? |
| Theo dõi retry | Partial retry được biểu diễn ra sao? |
| Tìm theo team | Metadata hoặc tag nào được hỗ trợ? |
| Xem test case | Cần instrumentation hoặc report upload nào? |

Compatibility matrix là nguồn để chọn đường setup. Phép kiểm tra trên dữ liệu thật là nguồn để xác nhận setup đang có hiệu lực.

Nếu provider không hỗ trợ một khả năng, ghi đó là giới hạn tính năng thay vì cố sửa query để làm dữ liệu xuất hiện. Nếu provider có hỗ trợ nhưng dữ liệu thiếu, mới điều tra cấu hình và đường thu thập.

Với provider tùy chỉnh, sử dụng hướng dẫn và schema chính thức tương ứng. Không tự gửi JSON bắt chước một provider khác vì thấy cấu trúc trên giao diện có vẻ giống nhau.

## 19. Xử lý trường hợp không thấy dữ liệu theo từng lớp

Điều tra từ gần nguồn nhất:

```mermaid
flowchart TD
    A[Không thấy run trong Datadog] --> B{Có run nguồn?}
    B -->|Không| C[Kiểm tra trigger và cấu hình CI]
    B -->|Có| D{Đúng account và repository?}
    D -->|Không| E[Sửa phạm vi installation hoặc integration]
    D -->|Có| F{Đúng site và time range?}
    F -->|Không| G[Chọn lại phạm vi xem]
    F -->|Có| H{Đang xem đúng branch và execution?}
    H -->|Không| I[Tìm execution cụ thể]
    H -->|Có| J[Kiểm tra quyền, kết nối và trạng thái thu thập]
```

Bảng ghi kết quả kiểm tra:

| Câu hỏi | Bằng chứng phù hợp |
| --- | --- |
| Workflow có chạy không? | Run URL và trạng thái ở provider |
| Run có kết thúc không? | Thời điểm và kết quả cuối |
| Repository được cấp không? | Phạm vi app/integration hiện tại |
| Đã bật CI cho repository chưa? | Cấu hình hiệu lực ở Datadog |
| Đang xem đúng tổ chức/site không? | Organization và site đang chọn |
| Query có quá hẹp không? | Tìm theo run/commit và mở rộng có kiểm soát |
| Branch có bị lọc không? | Phạm vi list/execution đang dùng |
| Có lỗi gửi dữ liệu không? | Log hoặc kiểm tra kết nối của cơ chế thu thập |

Một số provider chỉ có đủ thông tin sau khi pipeline hoàn tất; “Pipeline not found” có thể liên quan dữ liệu đang thu từng phần. Với trạng thái running, thiếu sự kiện từ provider cũng có thể khiến trạng thái chưa được cập nhật như nguồn. [CI Visibility Troubleshooting](https://docs.datadoghq.com/cicd/troubleshooting/pipelines/).

Vì vậy, xác nhận trạng thái ở provider trước khi kết luận “pipeline vẫn chạy” hoặc “pipeline chưa từng tồn tại”.

Không xóa và tạo lại integration như bước đầu tiên. Việc đó có thể làm mất cơ hội hiểu lỗi nằm ở phạm vi, quyền, mạng hay bộ lọc.

## 20. Xử lý dữ liệu có nhưng không đúng kỳ vọng

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Có workflow, không thấy run feature branch | Trang tổng hợp, branch filter và time range |
| Tên giống nhưng commit khác | Đang xem nhầm run hoặc repository |
| Run thành công nhưng có log error | Lệnh có xử lý lỗi hoặc cho phép tiếp tục không? |
| Job bị skip | Dependency/condition của workflow nguồn |
| Có execution nhưng không có test cases | Setup test-level data theo ngôn ngữ/framework |
| Có trạng thái nhưng không có log | Logs Storage và phạm vi ingest log |
| Có job nhưng không có host metrics | Runner identity và đường Agent/correlation |
| Thời gian khác nguồn | Đang so queue, wall-clock, execution hay retry? |
| Nhiều execution cho cùng commit | Workflow khác, run khác hoặc attempts |
| Đang chạy ở Datadog nhưng nguồn đã xong | Độ mới của dữ liệu và sự kiện trạng thái |

Chưa thấy một trường không có nghĩa cần thay toàn bộ pipeline. Chọn đúng lớp dữ liệu và tìm cấu hình liên quan.

Nếu dữ liệu lỗi ở một job đặc biệt, so nó với một job bình thường trong cùng run. Sự khác biệt có thể nằm ở container, runner, reusable workflow hoặc cách tạo metadata; đừng suy ra toàn bộ repository đều mất quan sát.

Khi báo vấn đề cho người quản lý integration, đưa một run nguồn cụ thể và một execution cụ thể. “Pipeline không lên” thiếu định danh thường khiến người tiếp nhận phải hỏi lại từ đầu.

## 21. Đặt tên và tag để phục vụ quản lý

Tên workflow nên phản ánh quy trình ổn định. Thông tin thay đổi theo từng run như commit hoặc run number nên dùng metadata tương ứng thay vì đưa hết vào tên workflow.

Ví dụ quy ước của đội:

```text
Workflow: Checkout build and test
Job: Unit tests
Job: Integration tests
Job: Package artifact
Owner: Commerce team
Repository: checkout-service
```

Nếu mỗi lần chạy đổi workflow name thành một chuỗi ngẫu nhiên, việc so xu hướng có thể bị chia vụn.

Một số nguyên tắc quản lý dữ liệu:

- Team có danh tính và người chịu trách nhiệm rõ.
- Repository được nhận diện thống nhất.
- Branch và commit giữ đúng ngữ nghĩa nguồn.
- Môi trường CI được phân biệt với deployment target.
- Các chiều phân nhóm có mục đích vận hành.
- Dữ liệu nhạy cảm không trở thành tag hay tên job.

Không biến token, địa chỉ email khách hàng, payload request hoặc toàn bộ lỗi thành tag tự định nghĩa. Chi tiết điều tra nên ở nguồn phù hợp và có quyền truy cập tương ứng.

Việc chuẩn hóa không có nghĩa sửa mọi tên hiện có ngay. Bắt đầu bằng quy ước cho phần tích hợp mới và ghi ánh xạ cho dữ liệu đang dùng.

## 22. Kiểm soát chi phí và phạm vi thu thập

Mở rộng từ một repository sang cả organization là thay đổi phạm vi dữ liệu. Cần nhìn cả giá trị thu được và lượng dữ liệu bổ sung.

CI/CD Optimization có cách tính usage/billing riêng; tài liệu hiện hành mô tả committers dựa trên Git author email và các điều kiện tính theo tháng, cùng quy tắc cho test spans. Đối chiếu trang billing và hợp đồng của tổ chức khi mở rộng. [CI/CD Optimization Billing](https://docs.datadoghq.com/account_management/billing/ci_visibility/).

Không ước lượng chi phí chỉ bằng số workflow file. Hai repository có cùng số file nhưng số người đóng góp, số lần chạy và log volume rất khác nhau.

Một bảng theo dõi mở rộng:

| Nội dung | Cần ghi |
| --- | --- |
| Repository mới | Chủ sở hữu và mục đích |
| Tần suất chạy | PR, push, lịch hoặc thủ công |
| Logs | Có cần lưu, loại nào, retention nào |
| Tests | Có thu test-level data không |
| Runner | Có thêm hạ tầng quan sát không |
| Người sử dụng | Team nào điều tra dữ liệu |
| Giá trị kỳ vọng | Giảm thời gian tìm lỗi, theo dõi bottleneck hay mục tiêu khác |

Nếu một repository không có người sử dụng dữ liệu và không có mục tiêu rõ, nên xác định lại nhu cầu trước khi mở thêm nhiều lớp thu thập.

Với log, ưu tiên nội dung phục vụ lỗi và hiệu năng CI. Không bật output cực chi tiết cho mọi công cụ chỉ để có nhiều dữ liệu; volume và nội dung cần phù hợp câu hỏi.

## 23. Phân biệt quan sát với hành động tự động trên CI

Một integration để xem pipeline có thể cùng tồn tại với tính năng phân tích, comment, retry hoặc workflow automation. Những khả năng này có tác động khác nhau tới quy trình CI.

Bảng phân loại:

| Hành vi | Tác động |
| --- | --- |
| Xem trạng thái và metadata | Phục vụ quan sát |
| Lưu log | Thêm dữ liệu và chính sách truy cập/lưu giữ |
| Phân tích lỗi | Thêm diễn giải cần được đối chiếu |
| Viết comment vào PR | Ghi nội dung lên repository |
| Retry job | Tạo thêm công việc thực thi |
| Chặn merge hoặc deployment | Thay đổi luồng phát hành |

Không mở rộng từ quan sát sang hành động tự động chỉ vì integration đã có kết nối.

Nếu muốn dùng retry hoặc comment, kiểm tra riêng permissions, phạm vi repository và hành vi cụ thể của tính năng đó. Một mô hình quan sát dùng quyền đọc không tự là mô hình cho mọi tính năng ghi.

Khi một công cụ phân tích gợi ý nguyên nhân, đối chiếu với log và kết quả thực thi. Gợi ý có ích để bắt đầu điều tra nhưng không thay thế việc xác nhận command, dependency hoặc điều kiện đã gây lỗi.

Trong bài thực hành đầu tiên, chỉ cần chứng minh dữ liệu pipeline đúng. Các quyết định tự động có thể được thiết kế sau với quyền và tiêu chí riêng.

## 24. Hồ sơ hoàn tất tích hợp có thể bàn giao

Một hồ sơ ngắn nên trả lời:

```text
Phạm vi:
Provider, account/organization, repository/project, Datadog site.

Cơ chế:
GitHub App hoặc integration/plugin theo provider.

Quyền và chủ sở hữu:
Nhóm quản lý installation, credentials và cấu hình.
Không ghi secret.

Đã xác minh:
- Run thành công: URL nguồn và execution trong Datadog.
- Run thất bại: URL nguồn và execution trong Datadog.
- Commit, branch và jobs đã đối chiếu.
- Liên kết về provider mở đúng run.

Chưa thiết lập:
Logs Storage, test-level data, runner correlation hoặc tính năng khác
nếu chưa nằm trong phạm vi.

Giới hạn:
Provider feature, quyền, mạng hoặc độ bao phủ đã biết.

Vận hành:
Người tiếp nhận, cách kiểm tra khi dữ liệu không xuất hiện,
và phạm vi mở rộng tiếp theo nếu có.
```

Không ghi “CI/CD đã hoàn tất quan sát end-to-end” nếu mới xác minh hai run pipeline. Mô tả đúng phạm vi giúp nhóm sau biết còn gì phải cấu hình.

Cũng không dùng một pipeline smoke thành công làm bằng chứng chất lượng mã của ứng dụng. Workflow mẫu không chạy test sản phẩm; nó chỉ kiểm tra đường quan sát.

## 25. Bài thực hành theo trình tự

Thực hiện trên repository và tài khoản đã được phép dùng.

### Bước 1: Chọn provider và repository

Ghi tổ chức, site, repository/project và chủ sở hữu. Xác nhận nguồn tài liệu setup phù hợp với provider và phiên bản.

### Bước 2: Cấu hình tích hợp

Với GitHub, hoàn tất app installation và phạm vi CI Visibility. Với GitLab hoặc Jenkins, dùng luồng chính thức tương ứng. Ghi vị trí cấu hình, không ghi credentials.

### Bước 3: Chuẩn bị run đối chiếu

Dùng workflow mẫu hoặc pipeline sẵn có có kết quả đã biết. Nếu dùng mẫu, đưa file vào repository theo quy trình của đội và bảo đảm trigger thủ công hoạt động.

### Bước 4: Đối chiếu thành công

Chạy hoặc chọn một run thành công. Tìm execution đúng, so repository, workflow, commit, branch, jobs và link nguồn.

### Bước 5: Đối chiếu thất bại

Dùng lỗi chủ đích của workflow mẫu hoặc run lỗi đã biết. Xác định đúng job thất bại và cách trạng thái được biểu diễn.

### Bước 6: Kiểm tra một trường hợp tìm kiếm khác

Tìm run trên branch khác hoặc xem run/attempt khác cùng commit. Giải thích vì sao không thể dùng mỗi tên workflow để nhận diện.

### Bước 7: Chọn một lớp quan sát bổ sung

Nếu có nhu cầu và quyền, kiểm tra log hoặc runner metrics. Nếu chưa thiết lập, ghi rõ điều kiện cần và không coi nó đã đạt.

### Bước 8: Viết hồ sơ bàn giao

Dùng mẫu ở trên, nêu phần đạt, phần chưa làm và cách tìm lại hai run. Người khác phải có thể mở đúng nguồn mà không cần hỏi người thực hành nhớ run nào.

Kết quả bài thực hành là một integration có bằng chứng đối chiếu được. Từ nền tảng đó, đội có thể phân tích thời gian chờ, lỗi lặp lại và chất lượng quy trình phát hành bằng dữ liệu có danh tính và phạm vi rõ ràng.
