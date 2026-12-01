# Rà soát pipeline bằng kết quả thực thi và nhu cầu bàn giao thực tế

Một pipeline GitLab CI/CD có thể hợp lệ về cú pháp nhưng vẫn chưa đáp ứng cách nhóm phát triển và vận hành giao phần mềm. Pipeline có thể chạy xanh nhưng bỏ qua một kiểm tra quan trọng, mất quá nhiều thời gian chờ runner, tạo artifact không đủ thông tin để phát hành, hoặc triển khai được ở môi trường thử nghiệm nhưng thiếu hướng dẫn để nhóm vận hành tiếp nhận. Vì vậy, thiết kế pipeline cần được rà soát bằng dữ liệu từ những lần chạy thật và đối chiếu với yêu cầu bàn giao của người nhận.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Việc rà soát sau khi pipeline đi vào sử dụng giúp xác nhận các bước đó phối hợp đúng, quản lý artifact, cache và secrets phù hợp, đồng thời hỗ trợ merge request và môi trường phát hành an toàn.

## Mục tiêu của một lần rà soát

Rà soát pipeline cần trả lời được bốn câu hỏi:

1. Pipeline có thực hiện đúng các kiểm tra và thao tác mà nhóm đã cam kết không?
2. Kết quả có ổn định, đủ nhanh và có thể giải thích khi xảy ra lỗi không?
3. Sản phẩm đầu ra có thể truy vết về commit, cấu hình và lần chạy đã tạo ra nó không?
4. Nhóm nhận bàn giao có đủ artifact, bằng chứng, hướng dẫn và quyền cần thiết để triển khai, vận hành hoặc khôi phục không?

Một trạng thái `success` chỉ cho biết GitLab đánh giá pipeline hoàn tất thành công theo cấu hình hiện tại. Nó không tự chứng minh rằng mọi kiểm tra bắt buộc đều đã chạy, artifact đã được lưu đủ lâu, môi trường đích đã được cập nhật đúng, hay nhóm vận hành đã nhận đủ thông tin. Người rà soát phải xem cả trạng thái pipeline, trạng thái từng job và kết quả nghiệp vụ của lần bàn giao.

## Xác định tiêu chí trước khi xem kết quả

Trước khi mở lịch sử pipeline, hãy xác định pipeline phục vụ luồng nào và ai sẽ nhận kết quả. Một pipeline cho merge request thường ưu tiên phản hồi nhanh, kiểm tra chất lượng và ngăn thay đổi không an toàn đi vào nhánh chính. Pipeline phát hành cần thêm định danh phiên bản, artifact có thể truy vết, kiểm soát triển khai và bằng chứng bàn giao. Pipeline chạy theo lịch có thể phục vụ kiểm tra định kỳ, đồng bộ hoặc bảo trì.

| Khía cạnh | Câu hỏi cần thống nhất | Bằng chứng cần tìm |
| --- | --- | --- |
| Đúng chức năng | Job bắt buộc nào phải chạy theo từng loại thay đổi? | Danh sách job, `rules`, `workflow:rules`, kết quả pipeline |
| Chất lượng | Kiểm thử và kiểm tra chất lượng nào là điều kiện phát hành? | JUnit, coverage, báo cáo phân tích, kết quả security scan |
| Tốc độ | Thời gian chờ và thời gian chạy có đáp ứng nhu cầu phản hồi không? | Thời điểm tạo job, thời lượng job, thời lượng pipeline, hàng đợi runner |
| Độ ổn định | Lỗi có lặp lại, phụ thuộc môi trường hay chỉ xuất hiện ngẫu nhiên? | Lịch sử job, log, retry, runner và nhóm nguyên nhân lỗi |
| Artifact | Có thể xác định chính xác gói nào được tạo từ commit nào không? | Tên, phiên bản, checksum, pipeline ID, thời hạn lưu artifact |
| Triển khai | Có kiểm soát đúng môi trường, quyền và bước xác nhận không? | Deployment job, environment history, approval và smoke test |
| Bàn giao | Người nhận có thể tiếp tục triển khai hoặc xử lý sự cố không? | Gói bàn giao, hướng dẫn, chủ sở hữu, quy trình rollback |

Tiêu chí nên có điều kiện kiểm chứng được. Ví dụ, “pipeline phải nhanh” chưa đủ rõ; nhóm cần xác định thời gian phản hồi mong muốn cho merge request và theo dõi phân vị thời lượng qua nhiều lần chạy. “Có kiểm thử” cũng chưa đủ; cần xác định bộ kiểm thử nào là bắt buộc, báo cáo nào phải được lưu và ai xử lý khi kết quả thất bại.

## Thu thập bằng chứng từ các lần chạy thực tế

Không nên kết luận chỉ từ một pipeline gần nhất. Hãy chọn các lần chạy đại diện cho cách hệ thống được sử dụng: merge request, push lên nhánh chính, tag phát hành, pipeline theo lịch và downstream pipeline nếu có. Khi một loại pipeline có nhiều nhánh hoặc môi trường khác nhau, cần kiểm tra các trường hợp có điều kiện khác nhau, chẳng hạn nhánh được bảo vệ và nhánh thông thường.

Với mỗi lần chạy, ghi lại ít nhất:

- Pipeline ID, URL, commit SHA, ref hoặc tag và `CI_PIPELINE_SOURCE`.
- Thời điểm chạy, trạng thái cuối cùng và tổng thời lượng.
- Job thất bại, bị bỏ qua, bị hủy, được retry hoặc chờ thao tác thủ công.
- Job có thời gian chạy hoặc thời gian chờ runner bất thường.
- Báo cáo kiểm thử, phân tích, bảo mật và kết quả triển khai.
- Artifact được tạo, thời hạn lưu và quan hệ với commit hoặc phiên bản.
- Môi trường đã thay đổi và kết quả kiểm tra sau triển khai.

Trong GitLab, có thể bắt đầu từ trang Pipelines của project, mở từng pipeline để xem graph và trạng thái job, sau đó mở log của các job cần điều tra. Dùng trang merge request, test report, artifact, environment và deployment history để bổ sung ngữ cảnh. Nếu nhóm tổng hợp dữ liệu qua API hoặc báo cáo nội bộ, cần lưu lại bộ lọc, khoảng thời gian và cách tính để người khác có thể tái lập kết luận.

### Đọc trạng thái pipeline một cách chính xác

Các trạng thái khác nhau mang ý nghĩa khác nhau. Không gộp tất cả job không chạy thành lỗi, và cũng không coi pipeline xanh là bằng chứng rằng mọi bước đã được thực hiện.

| Trạng thái hoặc dấu hiệu | Cách diễn giải khi rà soát |
| --- | --- |
| `success` | Pipeline hoàn tất theo các điều kiện đang cấu hình; vẫn cần kiểm tra job được phép thất bại và bước bắt buộc có bị bỏ qua hay không |
| `failed` | Có job làm pipeline thất bại; xác định lỗi thuộc mã nguồn, cấu hình, dependency, runner hay dịch vụ bên ngoài |
| `canceled` | Pipeline hoặc job bị hủy; tìm xem do người dùng, pipeline mới, timeout hay cơ chế tự động hủy |
| `skipped` | Job không chạy do điều kiện hoặc quan hệ phụ thuộc; xác nhận việc bỏ qua có đúng mục đích |
| `manual` / chờ thao tác | Cần người có quyền thực hiện hoặc xác nhận; kiểm tra đây là cổng phát hành dự kiến hay một điểm nghẽn chưa được xử lý |
| `allowed to fail` | Job được cấu hình không chặn pipeline khi thất bại; đánh giá xem kết quả đó có thực sự không bắt buộc không |
| `retry` | Job đã chạy lại; ghi nhận lần đầu thất bại và nguyên nhân, không chỉ lấy kết quả thành công cuối cùng |

Đặc biệt, kiểm tra `allow_failure`, `rules`, `when`, `needs` và `workflow:rules`. Một job kiểm tra bảo mật có `allow_failure: true` có thể không chặn pipeline dù phát hiện vấn đề. Một job bị `rules` loại khỏi pipeline không thể được tính là đã kiểm tra. Một deployment job ở trạng thái manual chưa phải là lần triển khai hoàn tất.

## Phân tích job, thời lượng và độ ổn định

Pipeline tổng thể cho biết kết quả cuối; trang chi tiết job cho biết điểm nghẽn. Với job chậm, phân biệt thời gian chờ runner với thời gian script thực thi. Nếu nhiều job cùng chờ runner, nguyên nhân có thể nằm ở sức chứa, tag, executor hoặc mức độ đồng thời của runner. Nếu job bắt đầu nhanh nhưng script chạy lâu, cần xem lại lệnh build, kiểm thử, tải dependency, cache và thao tác với dịch vụ bên ngoài.

Nên theo dõi xu hướng qua nhiều lần chạy thay vì chỉ dùng trung bình của một vài lần. Các chỉ số hữu ích gồm:

| Chỉ số | Cách xem | Ý nghĩa |
| --- | --- | --- |
| Tỷ lệ pipeline thành công | Số pipeline hoàn tất thành công chia cho tổng pipeline hoàn tất trong cùng phạm vi; công bố rõ cách xử lý pipeline bị hủy | Phản ánh độ tin cậy tổng thể, nhưng cần phân loại theo nguồn và loại pipeline |
| Thời lượng pipeline | Theo dõi median và p95 theo loại pipeline | Median mô tả lần chạy điển hình; p95 cho thấy nhóm lần chạy chậm |
| Thời gian chờ runner | So sánh lúc job được tạo với lúc runner bắt đầu thực thi | Phát hiện thiếu runner, tag không khớp hoặc giới hạn đồng thời |
| Tỷ lệ job retry | Số job cần chạy lại so với số job đã chạy | Dấu hiệu của test flaky, dịch vụ không ổn định hoặc lỗi hạ tầng |
| Tỷ lệ thất bại theo nguyên nhân | Phân loại lỗi theo mã nguồn, cấu hình, runner, dependency và dịch vụ ngoài | Giúp chọn đúng nơi cần sửa |
| Tỷ lệ kiểm thử không ổn định | Theo dõi test thay đổi kết quả giữa các lần chạy cùng điều kiện | Phát hiện flaky test và giảm niềm tin vào tín hiệu kiểm thử |
| Tỷ lệ cache có ích | So sánh thời lượng và log tải dependency giữa lần có cache và lần cache lạnh | Đánh giá cache có cải thiện thời gian mà vẫn giữ tính đúng đắn không |

Không nên tối ưu thời gian bằng cách bỏ kiểm tra bắt buộc hoặc tăng retry vô điều kiện. Retry có thể giúp vượt qua lỗi tạm thời, nhưng cũng có thể che giấu test không ổn định hoặc dịch vụ đang suy giảm. Khi dùng `retry`, cần giới hạn loại lỗi và số lần chạy lại theo mục đích, sau đó theo dõi tần suất retry như một chỉ số chất lượng.

Cache là cơ chế tăng tốc, không phải nơi lưu sản phẩm bàn giao. Cache có thể hết hạn, bị thay thế hoặc không có trên runner khác. Dùng artifacts hoặc registry cho đầu ra cần chuyển giữa job hay phát hành; xác minh pipeline vẫn có thể tạo sản phẩm hợp lệ khi cache lạnh.

## Kiểm tra chất lượng và bằng chứng kiểm thử

Job kiểm thử chỉ có giá trị khi kết quả có thể đọc, truy vết và gắn với đúng commit. Hãy kiểm tra:

- Bộ test nào đã chạy, bộ nào bị bỏ qua và lý do.
- Số test pass, fail, skipped và thời lượng; xác định test thất bại có lặp lại không.
- Báo cáo có được xuất ra đúng định dạng và hiển thị trong GitLab không.
- Coverage hoặc ngưỡng chất lượng có được áp dụng theo tiêu chí đã thống nhất không.
- Các kiểm tra bảo mật, dependency và chất lượng mã có thực sự là cổng bắt buộc khi cần không.
- Log có đủ thông tin chẩn đoán nhưng không làm lộ token, mật khẩu hoặc dữ liệu nhạy cảm không.

Ví dụ, job kiểm thử có thể lưu JUnit report để người rà soát xem kết quả từng test:

```yaml
unit_test:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
    expire_in: 14 days
```

Lệnh kiểm thử trong ví dụ là script của dự án và cần tạo `reports/junit.xml`. Khi rà soát, mở Test report để xác nhận GitLab đã đọc báo cáo; nếu job thất bại trước khi tạo file, cần ghi nhận rằng không có báo cáo thay vì kết luận bộ test đã chạy đầy đủ. Không đưa nội dung secret vào report hoặc log để tiện điều tra.

## Xác minh artifact và khả năng truy vết

Artifact là một phần của hợp đồng bàn giao giữa các job và giữa nhóm tạo phần mềm với nhóm nhận. Một gói chỉ có thể sử dụng an toàn khi xác định được nó đến từ đâu, có nội dung gì và còn khả dụng trong khoảng thời gian cần thiết.

Kiểm tra các thuộc tính sau:

1. **Định danh:** tên gói, phiên bản, commit SHA, tag và pipeline ID.
2. **Tính toàn vẹn:** checksum hoặc chữ ký nếu quy trình phát hành yêu cầu.
3. **Nội dung:** file chạy, cấu hình mẫu, migration, manifest, báo cáo và tài liệu cần thiết.
4. **Tính nhất quán:** job triển khai dùng đúng artifact được tạo bởi pipeline đã kiểm thử; không build lại một gói khác ở bước deploy mà không có lý do và kiểm chứng.
5. **Thời hạn lưu:** `expire_in` đáp ứng thời gian review, phê duyệt, phát hành và điều tra sau phát hành.
6. **Quyền truy cập:** chỉ người và job cần thiết mới có thể tải hoặc sử dụng artifact.

Ví dụ, job đóng gói tạo một file duy nhất có thể truy vết:

```yaml
package_app:
  stage: package
  script:
    - mkdir -p dist
    - ./scripts/build-release.sh
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
    expire_in: 30 days
```

Trong lần rà soát, tải artifact từ pipeline mẫu và xác minh file, checksum, tên và commit tương ứng. Nếu quy trình phát hành cần lưu gói lâu hơn thời hạn artifact, hãy chuyển gói đã được xác nhận vào package registry hoặc hệ thống lưu trữ phát hành phù hợp. Không dựa vào cache để giữ gói phát hành.

## Đánh giá triển khai và bàn giao cho môi trường vận hành

Một pipeline có thể build và test thành công nhưng vẫn chưa sẵn sàng bàn giao. Người nhận cần biết gói nào được triển khai, triển khai ở đâu, cần cấu hình gì, ai phê duyệt và cách xử lý khi triển khai lỗi.

Rà soát deployment job và environment theo các câu hỏi:

- Job triển khai có chỉ chạy trên đúng branch, tag hoặc pipeline source không?
- Môi trường được khai báo bằng `environment:name` có khớp với mục tiêu thực tế không?
- Secret có được lưu trong CI/CD variables hoặc secret manager và giới hạn theo quyền, protected ref, environment scope không?
- Có kiểm soát phê duyệt trước khi thay đổi production không?
- Các lần triển khai cùng môi trường có được tuần tự hóa khi cần, ví dụ bằng `resource_group` không?
- Sau deploy có smoke test hoặc kiểm tra sức khỏe dịch vụ không?
- Có hướng dẫn rollback, điều kiện kích hoạt rollback và người chịu trách nhiệm không?
- Deployment history có thể truy về commit, pipeline và artifact tương ứng không?

Ví dụ job triển khai staging lấy đúng artifact từ job đóng gói:

```yaml
deploy_staging:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
  environment:
    name: staging
  resource_group: staging
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
  script:
    - ./scripts/deploy.sh dist/app.tar.gz
    - ./scripts/smoke-test.sh staging
```

Trong ví dụ, job chỉ xuất hiện cho push lên nhánh mặc định và cần thao tác thủ công. `resource_group` giúp tuần tự hóa các job dùng cùng tài nguyên triển khai. Cấu hình bảo vệ environment và quyền phê duyệt cần được kiểm tra trong Settings của project; YAML đơn lẻ không thể chứng minh người nhận đã có đúng quyền. Script triển khai nên đọc secret từ môi trường chạy và không in giá trị đó ra log.

Với production, cần xác nhận quy trình phê duyệt và bảo vệ môi trường theo chính sách của tổ chức. Pipeline review nên kiểm tra cả trường hợp được phê duyệt, bị từ chối, bị hủy và triển khai thất bại để người nhận hiểu hành vi thực tế.

## Đối chiếu nhu cầu bàn giao với nội dung pipeline tạo ra

Trước khi đánh dấu bàn giao hoàn tất, lập bảng đối chiếu giữa yêu cầu của nhóm nhận và bằng chứng thực tế. Một yêu cầu chỉ được xem là đáp ứng khi có đầu ra cụ thể hoặc có người chịu trách nhiệm rõ ràng cho phần nằm ngoài pipeline.

| Nhu cầu của người nhận | Bằng chứng hoặc đầu ra cần bàn giao | Cách xác nhận |
| --- | --- | --- |
| Biết phiên bản được phát hành | Tag, commit SHA, pipeline ID và version của gói | Đối chiếu metadata giữa pipeline và artifact |
| Cài đặt hoặc triển khai được | Artifact, cấu hình mẫu, thứ tự triển khai và biến cần thiết theo tên | Thực hiện thử theo hướng dẫn trong môi trường phù hợp |
| Biết chất lượng bản phát hành | Test report, coverage và báo cáo scan theo yêu cầu | Xem report gắn với đúng pipeline và commit |
| Biết thay đổi ảnh hưởng đến hệ thống | Release notes, migration hoặc thay đổi cấu hình | Review nội dung và xác nhận tương thích |
| Có thể xử lý sự cố | Log cần thiết, smoke test, dashboard hoặc hướng dẫn chẩn đoán | Kiểm tra quyền truy cập và thử quy trình xử lý |
| Có thể khôi phục | Artifact phiên bản trước, backup hoặc migration rollback và hướng dẫn | Diễn tập hoặc xác minh quy trình khôi phục đã được kiểm chứng |
| Biết ai tiếp nhận | Nhóm sở hữu, người trực vận hành và kênh escalation theo quy trình nội bộ | Xác nhận người nhận và trách nhiệm đã được thống nhất |

Không ghi giá trị secret vào tài liệu bàn giao. Chỉ ghi tên biến, mục đích, nơi cấu hình và người hoặc nhóm có quyền cấp giá trị. Nếu một bước yêu cầu thao tác ngoài GitLab, phải nêu rõ chủ sở hữu và cách xác nhận hoàn tất.

## Ghi nhận phát hiện và quyết định bảo trì

Một phát hiện hữu ích cần có bằng chứng, ảnh hưởng và hành động đề xuất. Tránh ghi nhận chung chung như “pipeline không ổn định” hoặc “job chạy chậm”. Hãy chỉ ra pipeline ID, job, thời điểm, log liên quan, số lần tái diễn và tác động đến người sử dụng.

Có thể phân loại mức ưu tiên theo ảnh hưởng:

| Mức | Ví dụ | Hành động |
| --- | --- | --- |
| Khẩn cấp | Secret xuất hiện trong log; pipeline cho phép phát hành khi kiểm tra bắt buộc bị bỏ qua; artifact không xác định được nguồn | Ngăn phát hành hoặc thu hồi quyền truy cập theo quy trình; xử lý trước khi tiếp tục |
| Cao | Deployment sai môi trường; gói phát hành không thể truy vết; test bắt buộc thất bại nhưng không chặn pipeline | Sửa cấu hình hoặc cổng kiểm soát và xác minh lại trên luồng liên quan |
| Trung bình | Retry thường xuyên, flaky test, runner queue kéo dài, artifact hết hạn trước khi review hoàn tất | Tạo công việc bảo trì có chủ sở hữu và thời hạn; theo dõi xu hướng sau sửa |
| Thấp | Log khó đọc, tên job hoặc artifact chưa nhất quán, hướng dẫn bàn giao thiếu chi tiết phụ | Cải thiện dần để giảm chi phí vận hành và hỗ trợ |

Mỗi phát hiện nên có người phụ trách, hạn xử lý, tiêu chí hoàn tất và lần pipeline dùng để xác minh. Khi sửa `.gitlab-ci.yml`, hãy ghi rõ thay đổi ảnh hưởng đến loại pipeline nào, job nào và môi trường nào. Không mở rộng rule chỉ để làm một pipeline xanh nếu điều đó khiến kiểm tra hoặc deployment chạy ở ngữ cảnh không phù hợp.

## Quy trình rà soát và cải tiến theo vòng lặp

Một vòng rà soát có thể thực hiện theo trình tự sau:

1. **Chốt phạm vi:** xác định project, khoảng thời gian, loại pipeline, nhánh, tag và môi trường cần xem.
2. **Chốt tiêu chí:** thống nhất kiểm tra bắt buộc, mục tiêu thời lượng, yêu cầu artifact và nội dung bàn giao.
3. **Lấy mẫu thực thi:** chọn các pipeline đại diện, bao gồm cả trường hợp thành công và thất bại nếu có.
4. **Đọc kết quả tổng thể:** phân tích trạng thái, thời lượng, job bị bỏ qua, job retry và thao tác manual.
5. **Đi sâu vào bằng chứng:** mở log, test report, scan report, artifact, runner và deployment history.
6. **Đối chiếu bàn giao:** kiểm tra phiên bản, checksum, tài liệu, cấu hình, quyền, phê duyệt, smoke test và rollback.
7. **Ghi phát hiện:** nêu bằng chứng, ảnh hưởng, mức ưu tiên, chủ sở hữu và tiêu chí hoàn tất.
8. **Sửa có kiểm soát:** thay đổi rule, job, stage, runner, cache, artifact hoặc hướng dẫn theo phát hiện đã xác nhận.
9. **Chạy lại và so sánh:** dùng cùng loại pipeline và điều kiện tương đương; xác minh không làm mất kiểm tra bắt buộc hoặc thay đổi ngoài dự kiến.
10. **Cập nhật bàn giao:** điều chỉnh hướng dẫn và thông tin cho nhóm nhận; lưu liên kết đến pipeline và artifact làm bằng chứng.

Sau khi thay đổi, nên kiểm tra cả đường chạy bình thường và các trường hợp biên có liên quan. Ví dụ, khi sửa `rules`, thử pipeline push, merge request và tag theo phạm vi mong muốn. Khi sửa artifact, xác nhận job downstream tải đúng file. Khi sửa deployment, kiểm tra quyền, environment và cách xử lý khi thao tác bị hủy.

## Mẫu biên bản rà soát pipeline

Mẫu sau giúp nhóm ghi nhận kết quả nhất quán và có thể tiếp tục ở lần bảo trì tiếp theo:

```text
Project:
Khoảng thời gian rà soát:
Người rà soát:
Loại pipeline / ref / environment:

Pipeline ID và URL đại diện:
Commit SHA / tag:
Kết quả tổng thể:
Thời lượng pipeline:
Job thất bại / skipped / manual / retried:
Test report và kết quả scan:
Artifact, checksum và thời hạn lưu:
Deployment và smoke test:

Phát hiện:
- Bằng chứng (pipeline ID, job, log hoặc report):
- Ảnh hưởng:
- Mức ưu tiên:
- Hành động:
- Người phụ trách:
- Tiêu chí xác minh hoàn tất:

Nhu cầu bàn giao còn thiếu:
Người/nhóm tiếp nhận:
Liên kết tài liệu và artifact:
Quyết định: Đạt / Đạt có điều kiện / Chưa đạt
Điều kiện hoặc công việc còn mở:
```

## Ví dụ thực hành: pipeline xanh nhưng chưa đủ điều kiện bàn giao

Một nhóm có pipeline gồm lint, unit test, build và deploy staging. Lịch sử gần đây cho thấy hầu hết pipeline đều `success`. Khi rà soát chi tiết, nhóm phát hiện:

- Job kiểm tra dependency được đặt `allow_failure: true`, dù quy trình phát hành yêu cầu xử lý lỗ hổng mức nghiêm trọng trước khi phát hành.
- Unit test có retry; một test thường thất bại ở lần đầu nhưng thành công ở lần chạy lại.
- Artifact build chỉ được giữ trong thời gian ngắn hơn khoảng thời gian nhóm phát hành cần để phê duyệt.
- Deployment staging có smoke test, nhưng tài liệu bàn giao chưa chỉ rõ biến môi trường cần cấu hình và cách rollback.

Nhóm không kết luận pipeline đạt chỉ dựa vào trạng thái xanh. Họ ghi nhận bốn phát hiện riêng, xác định mức ưu tiên và chủ sở hữu. Sau đó, nhóm thống nhất ngưỡng security scan cần chặn phát hành, điều tra test flaky, điều chỉnh thời hạn lưu hoặc chuyển gói sang registry, rồi bổ sung hướng dẫn triển khai và rollback.

Khi xác minh lại, nhóm chạy các pipeline tương ứng với merge request và nhánh phát hành, kiểm tra báo cáo scan thực sự chặn khi có vi phạm, so sánh lịch sử retry, tải artifact để xác nhận checksum và thử làm theo hướng dẫn bàn giao. Chỉ khi có bằng chứng cho từng tiêu chí, nhóm mới đánh dấu các phát hiện đã đóng và xác nhận pipeline đáp ứng nhu cầu tiếp nhận.

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái `success` của pipeline chưa đủ để kết luận một bản phát hành đã sẵn sàng bàn giao?
2. Khi job mất nhiều thời gian, làm thế nào phân biệt thời gian chờ runner với thời gian thực thi script?
3. Vì sao cần ghi nhận cả lần chạy thất bại trước khi job retry thành công?
4. Cache và artifact có vai trò khác nhau như thế nào trong quy trình đóng gói và phát hành?
5. Người nhận bàn giao cần những thông tin nào để truy vết artifact về commit và pipeline đã tạo ra nó?
6. Khi sửa `rules`, cần kiểm tra những loại pipeline nào để tránh vô tình bỏ qua kiểm tra bắt buộc?
7. Một deployment job có `environment` và `resource_group` đã đủ chứng minh production được bảo vệ chưa? Cần xác minh thêm những thiết lập và bằng chứng nào?

Khi trả lời, hãy viện dẫn một lần chạy cụ thể, trạng thái job, report hoặc artifact tương ứng và tiêu chí bàn giao. Mục đích của rà soát là biến lịch sử thực thi thành bằng chứng để cải tiến pipeline và giúp nhóm nhận có thể tiếp tục công việc một cách an toàn, có thể truy vết.
