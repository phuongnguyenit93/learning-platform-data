# Tạo lỗi có chủ đích để hiểu điều kiện thành công hoặc thất bại

Một pipeline chỉ thực sự hữu ích khi nhóm hiểu vì sao nó thành công hoặc thất bại. Cách học trực quan là tạo một lỗi có chủ đích trong một job kiểm tra nhỏ, quan sát trạng thái job và pipeline, rồi thay đổi cấu hình để thấy điều kiện nào làm thay đổi kết quả.

Trong module **Thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`**, người học xây dựng pipeline từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Bài học này tập trung vào cách GitLab đánh giá kết quả thực thi, cách mã thoát của lệnh ảnh hưởng tới trạng thái job, và cách một lỗi được cho phép có thể ảnh hưởng tới trạng thái tổng thể của pipeline.

Ta sẽ sử dụng một pipeline kiểm tra đơn giản. Lỗi được tạo ra bằng một lệnh `exit 1` rõ ràng, có thể bật hoặc tắt trong môi trường thử nghiệm. Thao tác này giúp phân biệt lỗi cấu hình, lỗi khi chạy job và lỗi được cho phép mà không cần làm hỏng mã nguồn hay môi trường phát hành.

## 1. Thành công và thất bại được xác định ở đâu?

GitLab CI/CD có một số giai đoạn xử lý khác nhau. Khi có sự kiện như push hoặc tạo merge request, GitLab đánh giá cấu hình pipeline, xác định job nào được đưa vào pipeline, sau đó lập lịch các job cho runner. Runner thực thi script và gửi trạng thái, log cùng kết quả về GitLab.

Một pipeline có thể gặp vấn đề ở các lớp sau:

| Lớp | Ví dụ | Dấu hiệu thường thấy |
|---|---|---|
| Tạo pipeline và kiểm tra cấu hình | YAML sai cú pháp, khai báo job không hợp lệ, tham chiếu cấu hình không tồn tại | GitLab báo lỗi khi tạo pipeline; job chưa được runner thực thi |
| Điều kiện chọn pipeline hoặc job | `workflow: rules` không cho tạo pipeline; `rules` không đưa một job vào pipeline | Pipeline không được tạo hoặc job không xuất hiện trong pipeline đó |
| Lập lịch và runner | Không có runner phù hợp, runner bị tắt hoặc không nhận job | Job thường ở trạng thái pending/stuck; script chưa chạy |
| Thực thi script | Lệnh trả mã thoát khác 0, chương trình kiểm thử phát hiện lỗi | Job chuyển sang failed, trừ khi lỗi được cho phép |
| Tổng hợp trạng thái | Một job bắt buộc thất bại hoặc một job thất bại được cấu hình `allow_failure` | Pipeline có thể failed hoặc vẫn thành công kèm cảnh báo |

Điểm quan trọng là **pipeline chỉ có thể đánh giá kết quả thực thi sau khi pipeline được tạo và các job liên quan được chạy**. Một cấu hình YAML không hợp lệ là lỗi ở bước tạo pipeline; một lệnh `exit 1` là lỗi trong lúc runner thực thi job. Hai lỗi này cần cách điều tra khác nhau.

### Mã thoát của lệnh

Trong shell, mã thoát `0` thường biểu thị lệnh hoàn thành thành công; mã khác `0` biểu thị lệnh báo lỗi. Ví dụ:

```sh
echo "Kiểm tra hợp lệ"
exit 0
```

Lệnh `exit 0` kết thúc script với kết quả thành công. Ngược lại:

```sh
echo "Tạo lỗi để thử nghiệm"
exit 1
```

Lệnh `exit 1` kết thúc script với mã lỗi. Nếu job không cho phép lỗi, GitLab đánh dấu job là failed và lỗi đó có thể làm pipeline thất bại.

Một lệnh kiểm tra cũng có thể tự trả mã thoát khác 0 khi điều kiện không đạt:

```sh
test 2 -eq 2  # trả về 0
test 2 -eq 3  # trả về 1
```

Trong pipeline thực tế, các lệnh như kiểm thử đơn vị, kiểm tra định dạng, phân tích tĩnh hoặc xác minh file đầu ra thường trả mã thoát để thông báo kết quả cho CI/CD.

## 2. Tạo pipeline có một job thất bại có chủ đích

Trước khi thử nghiệm, hãy dùng một nhánh riêng, chẳng hạn `lab/intentional-failure`, trong repository thử nghiệm. Không đưa lệnh cố ý thất bại vào nhánh phát hành. Ví dụ dưới đây chỉ có stage kiểm tra, không có job triển khai.

Tạo hoặc cập nhật file `.gitlab-ci.yml`:

```yaml
stages:
  - verify
  - package

check_passes:
  stage: verify
  script:
    - echo "Chạy kiểm tra thành công"
    - test 2 -eq 2

fail_on_purpose:
  stage: verify
  script:
    - echo "Job này cố ý kết thúc với mã lỗi"
    - exit 1

package_demo:
  stage: package
  script:
    - echo "Đóng gói chỉ chạy khi stage verify hoàn thành"
```

Trong cấu hình này:

- `check_passes` chạy phép kiểm tra luôn đúng và kết thúc thành công.
- `fail_on_purpose` in thông báo rồi kết thúc với mã thoát `1`.
- `package_demo` thuộc stage sau, chỉ được chạy khi các job bắt buộc ở stage `verify` hoàn tất thành công.

Hai job trong cùng stage có thể được chạy song song nếu có đủ runner. Vì vậy, `check_passes` có thể thành công trong khi `fail_on_purpose` thất bại. Kết quả của một job không xóa trạng thái của job còn lại.

Với cấu hình mặc định `allow_failure: false`, lỗi ở `fail_on_purpose` là lỗi bắt buộc. Pipeline sẽ thất bại; stage `package` không được tiếp tục theo luồng stage thông thường. Tùy thời điểm và trạng thái thực thi, job cùng stage có thể đã hoàn thành hoặc vẫn đang chạy.

### Quan sát trên GitLab

Sau khi commit file vào nhánh thử nghiệm và mở pipeline tương ứng:

1. Mở **Build > Pipelines** trong project và chọn pipeline vừa chạy.
2. Quan sát trạng thái tổng thể của pipeline.
3. Mở job `check_passes`, xác nhận log hiển thị phép kiểm tra và job kết thúc thành công.
4. Mở job `fail_on_purpose`, tìm dòng thông báo do script in ra và mã thoát khác 0.
5. Quan sát `package_demo`. Vì stage kiểm tra có job bắt buộc thất bại, job ở stage sau sẽ không được thực thi theo luồng thông thường.

Khi đọc log, hãy tìm lệnh cuối cùng hoặc thông báo lỗi đầu tiên có liên quan. Dòng `exit 1` trong ví dụ là nguyên nhân được tạo ra có chủ đích. Trong một job thực tế, lỗi có thể xuất phát từ assertion thất bại, compiler, test runner, quyền truy cập, thiếu dependency hoặc kết nối tới dịch vụ ngoài.

## 3. Cho phép một job thất bại mà pipeline vẫn tiếp tục

Không phải lỗi nào cũng cần làm dừng toàn bộ quy trình. Một số job có thể mang tính thông tin, kiểm tra thử nghiệm hoặc chưa phải điều kiện bắt buộc. GitLab cung cấp thuộc tính `allow_failure` để xác định liệu job thất bại có làm pipeline bị coi là thất bại hay không.

Thử thay job `fail_on_purpose` bằng cấu hình sau:

```yaml
fail_on_purpose:
  stage: verify
  script:
    - echo "Job vẫn cố ý thất bại"
    - exit 1
  allow_failure: true
```

Lúc này, job vẫn được ghi nhận là failed và giao diện có thể hiển thị cảnh báo cho job. Tuy nhiên, GitLab coi lỗi đó là được cho phép khi tổng hợp trạng thái pipeline. Nếu các job bắt buộc còn lại thành công, pipeline có thể kết thúc thành công kèm cảnh báo và stage `package` có thể tiếp tục.

So sánh hai cấu hình:

| Cấu hình | Trạng thái job khi script trả mã 1 | Ảnh hưởng tới pipeline |
|---|---|---|
| `allow_failure: false` hoặc bỏ thuộc tính (mặc định với job thông thường) | Failed | Job bắt buộc thất bại có thể làm pipeline failed và ngăn stage sau chạy |
| `allow_failure: true` | Failed, được đánh dấu là lỗi được cho phép | Pipeline có thể tiếp tục; lỗi không làm pipeline thất bại nếu không có lỗi bắt buộc khác |

`allow_failure: true` không biến lệnh lỗi thành lệnh thành công. Nó thay đổi cách GitLab sử dụng kết quả job khi quyết định trạng thái pipeline. Vì vậy, hãy dùng thuộc tính này có chủ đích. Nếu áp dụng cho kiểm thử chất lượng bắt buộc hoặc bước kiểm tra bảo mật quan trọng, pipeline có thể xanh dù job đó phát hiện vấn đề.

### Khi nào nên dùng `allow_failure`?

Một số trường hợp có thể cân nhắc:

- Job phân tích thử nghiệm đang được triển khai dần và nhóm muốn thu thập kết quả trước khi biến nó thành điều kiện bắt buộc.
- Job tạo báo cáo phụ trợ không ảnh hưởng tới tính đúng đắn của artifact chính.
- Một kiểm tra không bắt buộc được chạy để cung cấp thêm thông tin cho người review.

Không nên cho phép lỗi đối với các bước cần bảo đảm chất lượng hoặc an toàn của bản phát hành, chẳng hạn kiểm thử bắt buộc, kiểm tra dependency có mức độ nghiêm trọng cao hoặc xác minh artifact trước khi triển khai production. Chính sách cụ thể cần phù hợp với mức độ rủi ro của sản phẩm.

## 4. Phân biệt lỗi, job bị bỏ qua và job đang chờ

Một pipeline không chỉ có hai trạng thái thành công và thất bại. Khi điều tra, cần đọc trạng thái của từng job và điều kiện khiến job được thực thi.

### Job không được chọn bởi rules

Ví dụ:

```yaml
lint_main:
  stage: verify
  script:
    - ./ci/lint.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
    - when: never
```

Job này chỉ được đưa vào pipeline khi điều kiện nhánh `main` khớp. Ở nhánh khác, quy tắc cuối cùng ngăn job được thêm vào pipeline. Đây là quyết định theo điều kiện, không phải lỗi do script thất bại.

Tương tự, `workflow: rules` điều khiển việc có tạo pipeline cho một sự kiện hay không. Nếu không có quy tắc nào cho phép tạo pipeline, có thể sẽ không có pipeline để chạy. Điều này khác với một pipeline đã chạy rồi chuyển sang failed.

### Job pending hoặc stuck

Job pending thường có nghĩa GitLab chưa tìm được runner phù hợp đang sẵn sàng nhận job, hoặc runner không đáp ứng điều kiện như tag, phạm vi sử dụng hay trạng thái hoạt động. Khi script chưa bắt đầu, không thể kết luận rằng mã nguồn đã gây ra lỗi thực thi.

Hãy kiểm tra:

- Job yêu cầu tag nào và runner có các tag tương ứng hay không.
- Runner có đang online và được phép nhận job của project hay không.
- Runner có giới hạn loại pipeline hoặc nhánh được phép chạy hay không.
- Runner có đủ năng lực và executor được cấu hình đúng hay không.

### Job manual

Job manual cần người dùng chủ động bấm chạy. Nếu job là tùy chọn, pipeline có thể tiếp tục mà không chạy job đó. Nếu job được cấu hình là điều kiện bắt buộc bằng `allow_failure: false`, pipeline có thể ở trạng thái blocked cho đến khi job được chạy hoặc xử lý theo chính sách của nhóm.

Ví dụ một cổng review thủ công trong môi trường thử nghiệm:

```yaml
manual_review:
  stage: verify
  script:
    - echo "Đã thực hiện bước review thủ công"
  when: manual
  allow_failure: false
```

Trong ví dụ này, job cần được kích hoạt thủ công và là điều kiện bắt buộc. Trạng thái blocked biểu thị pipeline đang chờ hành động, không có nghĩa script đã thất bại.

## 5. Luồng quyết định trạng thái pipeline

Sơ đồ sau mô tả cách phân biệt các trường hợp chính:

```mermaid
flowchart TD
    A[Push hoặc sự kiện tạo pipeline] --> B[GitLab kiểm tra cấu hình]
    B --> C{Cấu hình hợp lệ?}
    C -- Không --> D[Lỗi tạo pipeline]
    C -- Có --> E{Pipeline được workflow cho phép?}
    E -- Không --> F[Không tạo pipeline]
    E -- Có --> G[GitLab chọn các job theo rules]
    G --> H{Có runner nhận job?}
    H -- Chưa --> I[Job pending hoặc stuck]
    H -- Có --> J[Runner thực thi script]
    J --> K{Mã thoát thành công?}
    K -- Có --> L[Job passed]
    K -- Không --> M{allow_failure bật?}
    M -- Không --> N[Job failed bắt buộc]
    M -- Có --> O[Job failed được cho phép]
    L --> P[Tổng hợp kết quả pipeline]
    N --> P
    O --> P
    P --> Q{Còn lỗi bắt buộc?}
    Q -- Có --> R[Pipeline failed]
    Q -- Không --> S[Pipeline có thể thành công]
```

Sơ đồ là mô hình khái quát. Pipeline thực tế có thể có job manual, job bị hủy, dependency bằng `needs`, điều kiện `when: on_failure` hoặc nhiều nhánh thực thi. Các cơ chế này ảnh hưởng đến thời điểm job chạy và cách trạng thái được tổng hợp, nhưng không thay đổi ý nghĩa cơ bản của mã thoát và `allow_failure`.

## 6. Kiểm tra thất bại bằng assertion thay vì chỉ dùng exit 1

Lệnh `exit 1` hữu ích để minh họa cơ chế, nhưng kiểm thử thực tế thường thất bại khi một điều kiện mong đợi không đúng. Ví dụ, nhóm muốn xác nhận file đầu ra tồn tại:

```yaml
verify_output:
  stage: verify
  script:
    - ./ci/build.sh
    - test -f dist/application.zip
```

Lệnh `test -f` trả về mã thoát `0` nếu file tồn tại và là file thông thường; nếu file không tồn tại hoặc không thỏa điều kiện, lệnh trả về mã khác `0`. Khi đó job thất bại, giúp pipeline phát hiện build chưa tạo đúng đầu ra.

Có thể viết kiểm tra với thông báo dễ hiểu hơn:

```sh
if [ -f dist/application.zip ]; then
  echo "Đã tìm thấy artifact"
else
  echo "Không tìm thấy artifact dist/application.zip"
  exit 1
fi
```

Trong CI/CD, hãy ưu tiên kiểm tra điều kiện có ý nghĩa với sản phẩm: test phải pass, file đầu ra phải tồn tại, checksum phải đúng, cấu hình phải hợp lệ hoặc image phải được tạo thành công. Một lỗi có chủ đích chỉ là công cụ học tập và kiểm tra cách pipeline phản ứng.

## 7. Bài thực hành: thay đổi một điều kiện và dự đoán kết quả

Thực hiện trên nhánh thử nghiệm với pipeline không có quyền triển khai production.

**Bước 1 — Tạo trạng thái thất bại bắt buộc.**

Dùng pipeline ở mục 2, giữ `allow_failure` mặc định. Chạy pipeline và ghi lại trạng thái của `check_passes`, `fail_on_purpose`, `package_demo` và pipeline tổng thể.

**Bước 2 — Cho phép lỗi.**

Thêm `allow_failure: true` vào `fail_on_purpose`. Commit thay đổi và chạy pipeline lần nữa. Quan sát xem job có còn hiển thị thất bại hay không, pipeline có tiếp tục tới `package_demo` hay không và trạng thái tổng thể thay đổi thế nào.

**Bước 3 — Khôi phục thành công.**

Thay `exit 1` bằng `exit 0`, hoặc xóa lệnh cố ý thất bại. Chạy lại pipeline và xác nhận cả hai job ở stage `verify` đều thành công. Sau đó kiểm tra `package_demo` được thực thi.

**Bước 4 — Tạo một lỗi kiểm thử có ý nghĩa.**

Thay lệnh `exit` bằng một assertion, chẳng hạn `test -f dist/application.zip`. Chạy thử khi file chưa tồn tại, sau đó tạo file đúng vị trí và chạy lại. So sánh log và mã thoát của hai lần chạy.

**Bước 5 — Khôi phục cấu hình.**

Xóa job lỗi minh họa hoặc đưa nó về trạng thái kiểm tra bình thường trước khi hợp nhất thay đổi vào nhánh dùng chung. Xác nhận không còn lệnh cố ý thất bại trong pipeline phát hành.

Khi hoàn thành, người học cần giải thích được:

1. Vì sao một job thất bại làm pipeline thất bại trong lần chạy đầu?
2. Vì sao `allow_failure: true` có thể cho phép stage sau tiếp tục?
3. Job bị loại bởi `rules` khác gì job đã chạy và trả mã lỗi?
4. Job pending do thiếu runner có thể được xử lý ở lớp nào?
5. Vì sao kiểm thử bằng assertion có giá trị hơn một lệnh `exit 1` cố định trong pipeline thực tế?

## 8. Nguyên tắc an toàn khi tạo lỗi có chủ đích

Lỗi thử nghiệm có thể giúp nhóm kiểm tra khả năng phát hiện và xử lý sự cố, nhưng cần giới hạn phạm vi để tránh ảnh hưởng đến quy trình giao phần mềm.

- Thử nghiệm trên nhánh riêng hoặc project sandbox; thông báo rõ đây là thay đổi cố ý tạo lỗi.
- Chỉ dùng job kiểm tra không có quyền triển khai, xóa dữ liệu hoặc thay đổi hạ tầng.
- Không đưa secrets, token production hay thông tin xác thực nhạy cảm vào log để thử nghiệm.
- Không dùng runner có quyền truy cập production cho mã thử nghiệm từ nguồn chưa được tin cậy.
- Không đặt `allow_failure: true` lên bước kiểm tra bắt buộc chỉ để làm pipeline chuyển xanh.
- Sau khi quan sát xong, khôi phục cấu hình và xác nhận pipeline bình thường trước khi merge.

Một pipeline màu xanh không tự chứng minh sản phẩm an toàn hoặc đúng. Nó chỉ cho biết những job bắt buộc được đưa vào pipeline đã đáp ứng các điều kiện mà nhóm khai báo. Nếu thiếu kiểm thử hoặc vô tình cho phép lỗi, pipeline có thể thành công trong khi chất lượng vẫn chưa đạt.

## 9. Kết luận

Tạo lỗi có chủ đích là cách đơn giản để quan sát quan hệ giữa mã thoát của script, trạng thái job và kết quả tổng thể của pipeline. Lệnh trả mã thoát khác 0 thường làm job thất bại; nếu job là điều kiện bắt buộc, lỗi có thể làm pipeline thất bại và ngăn các stage sau tiếp tục. Khi `allow_failure: true` được cấu hình, job vẫn có thể thất bại nhưng lỗi được bỏ qua khi tổng hợp trạng thái pipeline.

Khi đọc một pipeline, hãy xác định trước cấu hình có tạo được pipeline hay không, job có được chọn theo rules hay không, runner đã thực thi script chưa, và lỗi có được cho phép hay không. Cách phân tích theo từng lớp giúp tìm đúng nguyên nhân, thiết kế kiểm thử đáng tin cậy và giữ cho quy trình GitLab CI/CD phản ánh đúng điều kiện chất lượng mà nhóm mong muốn.
