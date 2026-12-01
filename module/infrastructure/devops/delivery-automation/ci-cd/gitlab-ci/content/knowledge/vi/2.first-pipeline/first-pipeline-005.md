# Đọc trạng thái pipeline, job và nhật ký thực thi

Bài học thuộc chương **Pipeline đầu tiên** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module này hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`: tổ chức job và stage, điều khiển luồng chạy bằng rule, phân công công việc cho runner, rồi tự động build, kiểm thử, đóng gói và triển khai. Trong quá trình đó, người học cần biết đọc artifact, cache, secrets, merge request và môi trường phát hành. Bài học này tập trung vào cách quan sát một lần chạy để trả lời ba câu hỏi: pipeline đang ở đâu, job nào đang thực hiện công việc, và nhật ký cho biết điều gì đã xảy ra.

Sau bài học, bạn có thể:

- Tìm đúng pipeline theo nhánh, commit hoặc merge request.
- Phân biệt trạng thái pipeline với trạng thái của từng job.
- Đọc quan hệ giữa stage, job và runner để hiểu thứ tự thực thi.
- Mở nhật ký, xác định bước phát sinh lỗi và chọn hướng kiểm tra tiếp theo.
- Kiểm tra artifact và nhận biết các tình huống pending, skipped hoặc manual.

## 1. Pipeline, stage, job và runner liên hệ với nhau thế nào?

Khi GitLab nhận một sự kiện phù hợp với cấu hình CI/CD, chẳng hạn một lần push hoặc một merge request, GitLab tạo một **pipeline**. Pipeline là một lần thực thi cấu hình CI/CD gắn với một commit và một nguồn kích hoạt cụ thể. Nó tập hợp các **stage** và **job** cần chạy cho lần thực thi đó.

- **Stage** chia quy trình thành các chặng có ý nghĩa, ví dụ `validate`, `test`, `package` và `deploy`.
- **Job** là đơn vị công việc cụ thể, gồm các lệnh trong `script` và các thiết lập liên quan. Ví dụ `unit_test` là một job thuộc stage `test`.
- **Runner** là tác nhân nhận job và thực thi job trong môi trường được cấu hình. Runner phải phù hợp với các tag và yêu cầu của job.
- **Job log** (nhật ký thực thi, thường được gọi là trace) ghi lại những gì xảy ra trong một lần chạy job.

Với cách tổ chức stage mặc định, GitLab đợi các job trong stage hiện tại hoàn tất trước khi chuyển sang stage tiếp theo. Các job trong cùng một stage có thể chạy song song nếu có runner phù hợp. Nếu cấu hình dùng `needs`, GitLab có thể tổ chức luồng phụ thuộc theo job để một job bắt đầu sớm hơn mà không cần đợi toàn bộ stage trước kết thúc. Vì vậy, khi đọc pipeline, hãy quan sát cả quan hệ phụ thuộc thay vì chỉ suy luận từ thứ tự tên job.

```mermaid
flowchart LR
    C[Commit hoặc merge request] --> P[Pipeline]
    P --> V[Stage validate]
    V --> T[Stage test]
    T --> K[Stage package]
    K --> D[Stage deploy]
    V -. chứa .-> J1[Job lint]
    T -. chứa .-> J2[Job unit_test]
    K -. chứa .-> J3[Job package]
    D -. chứa .-> J4[Job deploy]
    J1 --> R[Runner thực thi job]
    J2 --> R
    J3 --> R
    J4 --> R
```

Sơ đồ thể hiện luồng đơn giản theo stage. Một pipeline thực tế có thể có nhiều job trong mỗi stage, các job chạy song song hoặc các nhánh phụ thuộc được tạo bởi `needs`.

## 2. Tìm và nhận diện đúng pipeline

Trong giao diện dự án GitLab, mở **Build > Pipelines** (tên hoặc vị trí mục có thể thay đổi đôi chút theo phiên bản GitLab và cách bố trí giao diện). Danh sách này cho biết các pipeline của dự án. Dùng bộ lọc nhánh hoặc trạng thái khi danh sách có nhiều lần chạy.

Trước khi mở một kết quả, đối chiếu các thông tin sau:

| Thông tin | Ý nghĩa khi kiểm tra |
|---|---|
| Trạng thái | Pipeline đã thành công, thất bại, đang chạy hay đang chờ? |
| Branch hoặc tag | Pipeline chạy trên nhánh hoặc tag nào? |
| Commit | Pipeline gắn với commit nào? Đối chiếu short SHA với thay đổi đang kiểm tra. |
| Nguồn kích hoạt | Pipeline đến từ push, merge request, lịch chạy, thao tác thủ công hay một pipeline khác? |
| Thời điểm và thời lượng | Pipeline bắt đầu khi nào và mất bao lâu? Có khác thường so với các lần chạy trước không? |
| Người kích hoạt | Ai hoặc tác nhân nào khởi tạo lần chạy? Thông tin này giúp truy vết khi cần. |

Một nhánh có thể có nhiều pipeline liên tiếp. Chọn pipeline mới nhất chưa chắc đã đúng: ví dụ, merge request có thể có pipeline riêng trong khi nhánh nguồn cũng có pipeline từ push. Hãy kiểm tra commit SHA và nguồn kích hoạt để chắc chắn bạn đang xem đúng lần chạy.

Khi mở pipeline, GitLab hiển thị các stage cùng những job thuộc từng stage. Mỗi job có trạng thái riêng. Chọn tên job để mở trang chi tiết và nhật ký của job đó. Nếu pipeline được tạo từ merge request, hãy kiểm tra liên kết đến merge request và commit liên quan để đặt kết quả trong đúng ngữ cảnh.

## 3. Đọc trạng thái pipeline và job

Trạng thái pipeline là kết quả tổng hợp của lần chạy. Trạng thái job mô tả tình trạng của một công việc cụ thể. Hai cấp này có liên quan nhưng không đồng nghĩa: một job có thể thành công trong khi job khác đang chạy hoặc thất bại.

Các trạng thái thường gặp gồm:

| Trạng thái | Cách hiểu | Điều nên kiểm tra |
|---|---|---|
| `created` | Pipeline hoặc job đã được tạo nhưng chưa bắt đầu thực thi. | Điều kiện khởi chạy và bước lập lịch tiếp theo. |
| `pending` | Job đang chờ runner nhận việc. | Runner có đang hoạt động, có tag phù hợp, có được phép chạy trên nhánh hoặc dự án này và còn khả năng nhận job không? |
| `preparing` | Runner đang chuẩn bị môi trường thực thi. | Thời gian khởi tạo executor, image hoặc môi trường runner. Trạng thái này có thể xuất hiện ở cấp job trong giao diện. |
| `waiting_for_resource` | Job đang chờ tài nguyên được khóa, thường liên quan đến `resource_group`. | Job khác có đang giữ tài nguyên đó hay không. |
| `running` | Job hoặc pipeline đang thực thi. | Job nào đang chạy, log có tiếp tục cập nhật và bước hiện tại mất bao lâu? |
| `success` | Các công việc bắt buộc đã hoàn tất thành công. | Kiểm tra thêm artifact và môi trường đích nếu mục tiêu là đóng gói hoặc triển khai. |
| `failed` | Có ít nhất một công việc bắt buộc thất bại. | Mở job thất bại và tìm lỗi đầu tiên có ý nghĩa trong log. |
| `canceled` | Lần chạy bị hủy, do người dùng hoặc cơ chế tự động. | Xác định ai hoặc điều kiện nào hủy pipeline; kiểm tra xem công việc đã tạo ra tác động bên ngoài chưa. |
| `skipped` | Công việc không được thực thi, thường do điều kiện trong cấu hình hoặc phụ thuộc. | Kiểm tra `rules`, điều kiện nhánh, nguồn pipeline và quan hệ `needs`. |
| `manual` | Công việc đang chờ người có quyền chọn chạy thủ công. | Kiểm tra nút chạy thủ công và cấu hình `allow_failure`. |
| `scheduled` | Pipeline được lên lịch chạy vào một thời điểm sau. | Kiểm tra lịch chạy và thời điểm dự kiến. |

Không phải mọi phiên bản hoặc màn hình GitLab đều trình bày tất cả trạng thái ở cùng một nơi. Một số trạng thái mô tả bước chuẩn bị hoặc chờ tài nguyên của job; màn hình tổng quan có thể chỉ hiển thị trạng thái tổng hợp của pipeline.

### Trạng thái tổng hợp không thay thế việc kiểm tra từng job

Giả sử pipeline có ba stage `validate`, `test` và `package`. Nếu job `lint` thành công nhưng `unit_test` thất bại, pipeline sẽ thất bại dù một job đã thành công. Nếu `package` chưa bắt đầu, đó là hệ quả của stage trước chưa hoàn tất theo luồng phụ thuộc.

Một số cấu hình cho phép job thất bại mà không làm pipeline thất bại bằng `allow_failure: true`. Điều này hữu ích với kiểm tra tùy chọn hoặc bước chưa bắt buộc, nhưng có nghĩa trạng thái `success` của pipeline không nhất thiết chứng minh mọi job đều thành công. Hãy mở danh sách job và xem job nào được đánh dấu cho phép thất bại.

Job `when: manual` cũng cần được đọc cùng `allow_failure`. Job thủ công tùy chọn có thể chưa chạy trong khi pipeline vẫn được coi là thành công. Job thủ công bắt buộc có thể giữ pipeline ở trạng thái chờ cho đến khi được chạy. Khi cần hành vi rõ ràng, hãy khai báo `allow_failure` tường minh thay vì dựa vào giá trị mặc định, vì giá trị mặc định có thể khác nhau tùy vị trí khai báo `when: manual`.

## 4. Đọc trang chi tiết và nhật ký của một job

Chọn job trong trang pipeline để xem thông tin chi tiết. Tùy phiên bản GitLab, trang này thường cho biết tên job, stage, trạng thái, thời điểm bắt đầu và kết thúc, thời lượng, runner thực thi và liên kết đến pipeline hoặc commit tương ứng.

Nhật ký giúp bạn dựng lại trình tự thực thi. Một job thường có các phần sau:

1. **Chuẩn bị runner và executor:** runner nhận job, chuẩn bị môi trường hoặc container image. Lỗi ở đây thường liên quan đến runner, image, quyền truy cập registry hoặc môi trường thực thi.
2. **Lấy mã nguồn:** runner tải mã nguồn của commit mà pipeline đại diện. Nếu lỗi xuất hiện ở bước này, hãy kiểm tra quyền truy cập repository, token và kết nối.
3. **Khôi phục cache hoặc tải artifact:** job có thể lấy dữ liệu đã lưu từ job trước hoặc tải artifact được truyền qua pipeline. Lỗi ở bước này thường liên quan đến đường dẫn, quyền truy cập, cấu hình cache hoặc artifact không tồn tại.
4. **Chạy script:** các lệnh trong `before_script` và `script` được thực thi. Đây thường là nơi xuất hiện lỗi từ lệnh build, kiểm thử, đóng gói hoặc triển khai.
5. **Tải artifact và lưu cache:** runner lưu các tệp được khai báo trong `artifacts` hoặc `cache`. Job có thể chạy xong script nhưng vẫn báo lỗi nếu bước tải lên thất bại.
6. **Dọn dẹp:** runner kết thúc môi trường và thu hồi tài nguyên sau job.

Các phần trong log có thể được thu gọn hoặc hiển thị với màu sắc để phân biệt lệnh và kết quả. Mở phần liên quan, đọc theo thứ tự thời gian và chú ý thời điểm lệnh bắt đầu, đầu ra của lệnh, mã thoát (exit code) và thông báo lỗi. Dòng cuối cùng như `Job failed` thường chỉ là kết luận; nguyên nhân có thể nằm ở nhiều dòng phía trên.

### Cách tìm nguyên nhân trong log

Khi một job thất bại, thực hiện lần lượt:

1. Xác nhận đúng job và đúng commit. Đọc tên stage, runner và thời lượng để biết phạm vi sự cố.
2. Tìm thông báo lỗi đầu tiên có thể giải thích việc dừng job, chẳng hạn lệnh không tìm thấy, kiểm thử thất bại, quyền bị từ chối, không tải được image hoặc hết thời gian chờ.
3. Đọc thêm các dòng ngay trước và sau lỗi. Chúng thường cho biết lệnh nào đang chạy, tham số nào được truyền và bước nào đã hoàn tất.
4. Đối chiếu lỗi với cấu hình job trong `.gitlab-ci.yml`: `script`, `rules`, `tags`, `timeout`, `artifacts`, `cache`, `needs` và các biến liên quan.
5. Xác định lỗi thuộc về mã nguồn, cấu hình pipeline, runner, dịch vụ bên ngoài hay dữ liệu đầu vào.
6. Chỉ retry khi có lý do cho rằng lỗi mang tính tạm thời và việc chạy lại an toàn. Nếu lỗi đến từ mã nguồn hoặc cấu hình chưa sửa, lần retry thường lặp lại cùng kết quả.

Ví dụ, log có thể kết thúc bằng `ERROR: Job failed: exit code 1`. Dòng này cho biết tiến trình trả về mã thoát khác 0, nhưng chưa chỉ ra nguyên nhân. Nếu vài dòng trước là `test_user_login ... FAILED`, hãy kiểm tra kết quả kiểm thử và thay đổi liên quan. Nếu log cho biết không thể tải container image, hãy kiểm tra registry, tên image, quyền truy cập và kết nối runner thay vì sửa bài kiểm thử.

## 5. Ví dụ: đọc kết quả của một pipeline đơn giản

Xét cấu hình minh họa sau. Pipeline chạy kiểm tra mã, kiểm thử, đóng gói artifact rồi chờ người dùng khởi chạy triển khai staging:

```yaml
stages:
  - validate
  - test
  - package
  - deploy

lint:
  stage: validate
  script:
    - echo "Checking source files"

unit_test:
  stage: test
  script:
    - echo "Running unit tests"

package_app:
  stage: package
  script:
    - mkdir -p dist
    - echo "sample package" > dist/build.txt
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

deploy_staging:
  stage: deploy
  script:
    - echo "Deploying to staging"
  environment:
    name: staging
  when: manual
  allow_failure: true
```

Khi mở pipeline tương ứng, hãy đọc kết quả theo từng chặng:

- `lint` thuộc `validate`. Nếu job này pending, kiểm tra runner và tag trước khi xem nội dung kiểm tra mã.
- `unit_test` chỉ chạy sau khi stage `validate` hoàn tất theo cấu hình stage mặc định. Nếu thất bại, mở log để tìm kiểm thử đầu tiên không đạt.
- `package_app` tạo thư mục `dist/` và khai báo thư mục đó là artifact. Trong log, xác nhận script hoàn tất và bước tải artifact lên thành công. Sau đó kiểm tra phần artifact trên trang job để chắc chắn tệp được lưu.
- `deploy_staging` là job thủ công tùy chọn trong ví dụ vì có `allow_failure: true`. Pipeline có thể thành công dù job này chưa được chạy. Khi cần triển khai, người có quyền chọn thao tác chạy job và theo dõi log của lần triển khai đó.

Ví dụ dùng lệnh `echo` để làm rõ luồng quan sát; nó không đại diện cho quy trình build hoặc triển khai thực tế. Trong dự án thật, thay các lệnh minh họa bằng công cụ build, kiểm thử và triển khai phù hợp.

## 6. Phân biệt lỗi pipeline, lỗi job và vấn đề runner

Một pipeline thất bại có thể xuất phát từ nhiều lớp khác nhau. Bảng dưới đây giúp chọn điểm bắt đầu khi điều tra:

| Dấu hiệu | Khả năng cần kiểm tra | Hướng xử lý ban đầu |
|---|---|---|
| Job ở `pending` trong thời gian dài | Không có runner phù hợp, runner bị tạm dừng/offline, tag không khớp, runner không được phép chạy trên nhánh hoặc đã hết năng lực nhận việc. | Kiểm tra tag của job, trạng thái và phạm vi runner, quyền chạy trên nhánh được bảo vệ, cùng giới hạn đồng thời. |
| Job chờ `waiting_for_resource` | Tài nguyên có cùng `resource_group` đang được job khác sử dụng. | Kiểm tra job đang giữ tài nguyên và thứ tự các lần triển khai. |
| Job ở `running` nhưng log không đổi | Lệnh đang chờ, tiến trình bị treo, kết nối dịch vụ ngoài bị chậm hoặc runner gặp vấn đề. | Xem dòng log cuối, thời lượng, timeout và trạng thái dịch vụ phụ thuộc. |
| Job thất bại ngay khi chuẩn bị | Không lấy được image, không khởi tạo được executor hoặc runner không truy cập được tài nguyên cần thiết. | Đọc phần chuẩn bị runner; kiểm tra image, registry, quyền và cấu hình runner. |
| Job thất bại trong `script` | Lệnh trả mã thoát lỗi, kiểm thử không đạt, thiếu dependency hoặc biến môi trường không đúng. | Xác định lệnh lỗi đầu tiên; tái hiện trong môi trường tương đương và kiểm tra cấu hình job. |
| Job thành công nhưng thiếu artifact | `paths` không khớp vị trí tệp, bước upload thất bại hoặc artifact đã hết hạn. | Đọc phần upload artifact, kiểm tra đường dẫn tương đối với thư mục làm việc và `expire_in`. |
| Job bị `skipped` | `rules` không khớp nguồn hoặc nhánh pipeline, hoặc điều kiện phụ thuộc khiến job không chạy. | Đối chiếu điều kiện `rules`, biến `CI_*`, nguồn pipeline và `needs`. |
| Pipeline thành công nhưng chưa triển khai | Job triển khai là manual hoặc không nằm trong luồng chạy của pipeline đó. | Mở stage deploy, xem trạng thái job và điều kiện thủ công. |

Đặc biệt, **pending không có nghĩa là script bị lỗi**: job còn chưa được runner thực thi. Ngược lại, job `running` lâu không tự động chứng minh runner hỏng; lệnh có thể đang chờ một dịch vụ hoặc tác vụ dài. Hãy dùng log và thông tin runner để phân biệt.

## 7. Kiểm tra artifact, cache và thông tin nhạy cảm

Artifact và cache đều có thể xuất hiện trong log, nhưng chúng phục vụ hai mục đích khác nhau:

- **Artifact** lưu đầu ra của job để người dùng tải xuống, để job khác sử dụng hoặc để giữ lại kết quả như báo cáo kiểm thử và gói build. Cấu hình `artifacts:paths` xác định tệp hoặc thư mục cần lưu; `expire_in` quy định thời hạn lưu nếu được cấu hình.
- **Cache** giúp tái sử dụng dữ liệu giữa các lần chạy, thường để giảm thời gian tải dependency. Cache có thể được runner chia sẻ hoặc tách theo key và chính sách cấu hình; không nên dùng cache như nơi lưu trữ đầu ra cần bảo đảm của một lần build.

Khi job cần đầu ra của job khác, kiểm tra job tạo artifact đã chạy thành công, đường dẫn artifact đúng và cấu hình tải artifact phù hợp. Nếu job thành công nhưng không thấy tệp, hãy xem log ở bước upload và kiểm tra thời hạn lưu. Với cache, cache miss không nhất thiết là lỗi: job có thể phải tải dependency lại. Hãy xác định cache có phải điều kiện bắt buộc của công việc hay chỉ là tối ưu hiệu năng.

Job log có thể được xem bởi người dùng có quyền truy cập phù hợp vào dự án. GitLab hỗ trợ che một số biến được đánh dấu masked, nhưng không nên coi log là nơi an toàn để in thông tin bí mật. Tránh dùng `echo` hoặc lệnh debug để xuất token, mật khẩu, private key hay toàn bộ môi trường. Nếu nghi ngờ bí mật đã xuất hiện trong log, xử lý theo quy trình thu hồi hoặc xoay vòng bí mật của dự án và giới hạn quyền truy cập log theo chính sách nội bộ.

## 8. Quy trình kiểm tra nhanh một pipeline

Khi nhận được thông báo pipeline thất bại hoặc bị treo, hãy đi theo trình tự sau:

1. **Định danh lần chạy:** mở đúng dự án, branch hoặc merge request; đối chiếu commit SHA và nguồn kích hoạt.
2. **Đọc trạng thái tổng thể:** xác định pipeline đang pending, running, success, failed, canceled hay chờ thao tác thủ công.
3. **Khoanh vùng job:** tìm job thất bại, pending lâu hoặc bị skipped; ghi lại stage và runner liên quan.
4. **Đọc log:** tìm bước cuối cùng hoàn tất và lỗi đầu tiên giải thích việc dừng; kiểm tra mã thoát và ngữ cảnh xung quanh.
5. **Đối chiếu cấu hình:** xem `rules`, `needs`, `tags`, `script`, `timeout`, artifact, cache và biến môi trường có liên quan.
6. **Xác minh kết quả đầu ra:** kiểm tra artifact, báo cáo kiểm thử hoặc môi trường triển khai nếu pipeline đã chạy đến các bước đó.
7. **Chọn hành động:** sửa nguyên nhân rồi tạo lần chạy mới, retry khi lỗi tạm thời và an toàn, hoặc chạy job manual khi quy trình yêu cầu.

Khi báo cáo sự cố cho nhóm, cung cấp đường dẫn pipeline, branch, commit SHA, pipeline ID, job ID, trạng thái, runner, thời điểm và đoạn log liên quan. Tóm tắt lệnh hoặc bước thất bại và điều đã kiểm tra. Không đưa token, mật khẩu hoặc giá trị bí mật vào báo cáo.

## 9. Tự kiểm tra

**Tình huống 1:** Pipeline đang `pending` và chưa có dòng log thực thi. Bạn nên kiểm tra điều gì trước?

Đáp án: kiểm tra runner có sẵn và phù hợp với job hay không, bao gồm tag, trạng thái hoạt động, quyền chạy trên nhánh hoặc dự án và khả năng nhận thêm job. Vì runner chưa thực thi job nên việc đọc `script` chưa phải bước điều tra đầu tiên.

**Tình huống 2:** Job `lint` thành công, `unit_test` thất bại và pipeline báo `failed`. Vì sao?

Đáp án: trạng thái pipeline tổng hợp kết quả các job. Một job thành công không bù cho một job bắt buộc thất bại. Hãy mở log `unit_test` để tìm kiểm thử hoặc lệnh gây lỗi.

**Tình huống 3:** Pipeline báo `success`, nhưng job triển khai có trạng thái `manual`. Điều đó có thể xảy ra không?

Đáp án: có. Nếu job manual là tùy chọn, chẳng hạn được cấu hình `allow_failure: true`, pipeline có thể thành công dù job chưa chạy. Cần xem trạng thái và cấu hình của job triển khai trước khi kết luận ứng dụng đã được phát hành.

**Tình huống 4:** Job tạo gói build thành công nhưng không tìm thấy tệp để tải xuống. Bạn kiểm tra đâu?

Đáp án: xem log ở bước upload artifact, đối chiếu `artifacts:paths` với vị trí tệp được tạo và kiểm tra thời hạn `expire_in`. Job script thành công không tự động bảo đảm tệp đã được lưu thành artifact.

Khi đọc được trạng thái pipeline, trạng thái từng job và log theo đúng ngữ cảnh, bạn có thể xác định lần chạy dừng ở đâu, lớp nào cần điều tra và kết quả nào đã được tạo. Đây là cơ sở để kiểm tra pipeline GitLab CI/CD một cách có hệ thống trước khi quyết định retry, sửa cấu hình hoặc tiếp tục phát hành.
