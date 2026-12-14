# Giới hạn công việc hậu xử lý có thể truy cập bí mật hoặc artifact

Trong module **DEVSECOPS_PIPELINE_SECURITY**, một job hậu xử lý thường chạy sau build, test, scan hoặc triển khai để tổng hợp báo cáo, tải artifact, gửi thông báo, dọn dẹp workspace hay chuẩn bị bản phát hành. Những công việc này thường được cấu hình để chạy ngay cả khi job trước thất bại. Vì vậy, chúng có thể tiếp cận dữ liệu do mã nguồn tạo ra trong một lần chạy chưa thành công hoặc chưa được tin cậy.

Rủi ro tăng cao khi job hậu xử lý vừa nhận artifact từ job trước vừa được cấp secret, token có quyền ghi, khóa ký hoặc credential triển khai. Nếu artifact hoặc dữ liệu đầu vào bị kiểm soát bởi mã chưa tin cậy, job hậu xử lý có thể trở thành cầu nối đưa dữ liệu độc hại vào ngữ cảnh có đặc quyền. Một pipeline an toàn cần tách rõ **quyền đọc báo cáo**, **quyền xử lý artifact**, **quyền sử dụng secret** và **quyền phát hành/triển khai**.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện job hậu xử lý và các bước `post` của action có thể chạy sau khi job chính hoàn tất hoặc thất bại.
- Xác định dữ liệu, artifact và secret mà từng job thực sự cần truy cập.
- Thiết kế job hậu xử lý với quyền token tối thiểu, không nhận secret không cần thiết và chạy trong môi trường cách ly.
- Kiểm tra artifact như dữ liệu không tin cậy trước khi phân tích, giải nén hoặc chuyển tiếp.
- Phân tách báo cáo/cleanup khỏi publish, ký và deploy; chỉ cấp credential cho job đáp ứng điều kiện tin cậy.
- Kiểm thử quyền truy cập âm tính và lưu bằng chứng cho quyết định cấp quyền trong pipeline.

## 1. Nhận diện công việc hậu xử lý

Job hậu xử lý là công việc chạy sau một bước chính để hoàn thiện quy trình, thu thập kết quả hoặc thực hiện hành động tiếp theo. Tùy nền tảng, nó có thể được biểu diễn bằng một job phụ thuộc qua `needs`, một điều kiện như `always()` hoặc `failure()`, một bước cleanup, một reusable workflow hoặc hook `post` của action.

Các công việc thường gặp gồm:

| Công việc | Đầu vào thường dùng | Quyền có thể cần | Rủi ro cần kiểm soát |
|---|---|---|---|
| Tổng hợp test result | JUnit XML, coverage, log test | Đọc artifact/báo cáo | Báo cáo có thể chứa dữ liệu do test hoặc mã ứng dụng tạo ra. |
| Đăng kết quả scan | SARIF, SBOM, báo cáo dependency | Ghi kết quả vào hệ thống scan hoặc SCM nếu tích hợp | Tệp báo cáo có thể không hợp lệ, rất lớn hoặc chứa nội dung độc hại đối với parser. |
| Gửi thông báo | Trạng thái job, commit SHA, liên kết báo cáo | Token gửi thông báo hoặc webhook | Nội dung đầu vào có thể chứa dữ liệu nhạy cảm hoặc chuỗi gây chèn lệnh/markup. |
| Thu thập log và artifact khi thất bại | Log, dump, file chẩn đoán | Đọc workspace hoặc artifact | Log có thể chứa secret; dump có thể chứa dữ liệu người dùng hoặc credential. |
| Dọn dẹp tài nguyên | ID môi trường tạm, tên resource, trạng thái job | Quyền xóa tài nguyên | Dữ liệu điều khiển có thể bị sửa để xóa nhầm tài nguyên hoặc vượt phạm vi. |
| Đóng gói và ký bản phát hành | Binary, package, digest, manifest | Khóa ký hoặc quyền truy cập dịch vụ ký | Artifact chưa xác minh có thể được ký như đầu ra đáng tin cậy. |
| Publish hoặc deploy | Artifact đã được duyệt, digest, provenance | Token ghi registry hoặc quyền deploy | Job có thể phát hành đầu ra sai nguồn nếu điều kiện tin cậy không được kiểm tra. |

Không phải mọi công việc chạy sau đều cần cùng một mức quyền. Job tổng hợp báo cáo thường chỉ cần đọc một số tệp cụ thể. Job gửi thông báo chỉ cần thông tin trạng thái đã được lọc. Job dọn dẹp cần quyền xóa trong một phạm vi resource tạm xác định. Job ký hoặc deploy là các bước có đặc quyền cao và phải có điều kiện riêng.

### Hai dạng hậu xử lý cần chú ý

**Job hậu xử lý riêng:** là job chạy sau một hoặc nhiều job khác, thường dùng quan hệ phụ thuộc và điều kiện trạng thái. Nó có thể chạy trên runner mới nhưng nhận artifact hoặc output từ job trước.

**Hook `post` của action:** là mã cleanup hoặc hậu xử lý do action khai báo, được runner gọi trong giai đoạn hoàn tất job sau phần thực thi chính. Vì nó chạy trong cùng job, hook có thể tiếp cận môi trường, workspace và trạng thái mà job đã sử dụng. Chỉ dùng action đáng tin cậy trong job có secret hoặc quyền nhạy cảm; pin action theo commit SHA đầy đủ và xem xét mã `post` khi đánh giá action.

## 2. Phân loại dữ liệu và quyền truy cập

Trước khi thiết kế job, hãy lập danh mục đầu vào và phân loại chúng. Artifact không tự động đáng tin chỉ vì được tải lên bởi một job trong cùng workflow. Nếu job tạo artifact thực thi mã từ pull request, nội dung artifact có thể do tác giả pull request kiểm soát.

| Loại dữ liệu | Ví dụ | Cách xử lý mặc định |
|---|---|---|
| Trạng thái điều phối | Kết quả job, commit SHA, run ID, tên nhánh | Dùng làm metadata sau khi kiểm tra định dạng và nguồn. |
| Báo cáo máy đọc được | JUnit, coverage, SARIF, SBOM | Xem là dữ liệu không tin cậy; xác thực schema, kích thước và parser. |
| Artifact build | Binary, package, container image, archive | Xác minh digest, nguồn tạo và provenance trước khi promote hoặc deploy. |
| Log và dữ liệu chẩn đoán | Console log, crash dump, file debug | Có thể chứa secret hoặc dữ liệu nhạy cảm; giới hạn quyền đọc và thời hạn lưu. |
| Secret và credential | Token SCM, webhook secret, cloud credential, khóa ký | Chỉ cấp cho job cụ thể, trong phạm vi và thời gian cần thiết. |
| Output do job tạo | Job output, environment file, cache key, tên artifact | Xem là dữ liệu có thể bị thao túng nếu job nguồn xử lý mã không tin cậy. |

Một số dữ liệu trông giống metadata nhưng vẫn có thể bị điều khiển. Ví dụ, tên branch, commit message, tên artifact, tiêu đề pull request, test name và thông báo lỗi có thể chứa ký tự đặc biệt hoặc nội dung được tạo bởi người gửi bên ngoài. Không đưa trực tiếp các giá trị này vào shell, truy vấn, đường dẫn hoặc thông báo có thể thực thi markup mà không kiểm tra và mã hóa phù hợp.

### Artifact là dữ liệu, không phải bằng chứng về độ tin cậy

Artifact là gói dữ liệu được lưu để truyền giữa các job hoặc lưu giữ sau lần chạy. Artifact chỉ chứng minh rằng một hệ thống đã lưu một tập tin dưới một tên nào đó. Nó không tự chứng minh:

- Tệp được tạo từ commit đã được review.
- Workflow và runner tạo ra tệp chưa bị xâm nhập.
- Nội dung chưa bị sửa hoặc thay thế sau khi tạo.
- Tệp an toàn để giải nén, parse hoặc thực thi.
- Tệp đã qua security gate hoặc được phép triển khai.

Để đưa artifact vào giai đoạn tin cậy cao hơn, cần xác minh digest, nguồn repository, commit SHA, workflow identity, builder, chữ ký/provenance và policy phát hành. Nếu thiếu một bằng chứng bắt buộc, job hậu xử lý chỉ nên phân tích trong phạm vi cách ly và không promote đầu ra.

## 3. Mô hình đe dọa đối với job hậu xử lý

Hãy giả định job trước có thể xử lý mã hoặc dữ liệu không tin cậy. Một pull request có thể thay đổi mã ứng dụng, test, script build, tệp báo cáo, tên file và nội dung artifact. Nếu job hậu xử lý tiêu thụ các đầu vào đó với quyền cao hơn, ranh giới giữa job không tin cậy và job có đặc quyền bị phá vỡ.

Các đường tấn công phổ biến gồm:

1. **Đánh cắp secret:** artifact hoặc log chứa lệnh hay nội dung khiến job hậu xử lý in ra biến môi trường, đọc file credential hoặc gửi token qua mạng.
2. **Chèn lệnh qua metadata:** branch name, commit message, tên file hoặc job output được nối vào shell command hay script.
3. **Khai thác parser:** báo cáo XML/JSON/SARIF hoặc archive có cấu trúc bất thường kích hoạt lỗi trong công cụ phân tích.
4. **Path traversal khi giải nén:** archive chứa đường dẫn tương đối thoát khỏi thư mục đích, ghi đè file khác hoặc tạo symlink ngoài phạm vi.
5. **Thực thi mã từ artifact:** job tải artifact rồi chạy script, binary hoặc package do job không tin cậy tạo ra.
6. **Đầu độc cache/workspace:** dữ liệu được lưu lại từ job trước ảnh hưởng job sau, đặc biệt khi runner dùng chung hoặc cache không phân vùng theo mức tin cậy.
7. **Lạm dụng quyền publish/deploy:** job luôn chạy sau test nhận token ghi registry hoặc credential production dù đầu vào chưa được xác minh.
8. **Rò rỉ qua báo cáo:** log, crash dump, test output hoặc thông báo chứa secret, thông tin cá nhân, URL nội bộ hoặc dữ liệu sản xuất.

### Ví dụ về đường nâng quyền

```mermaid
flowchart TD
    PR["Pull request không tin cậy"] --> TEST["Job test chạy mã và tạo report/artifact"]
    TEST --> ART["Artifact hoặc output có nội dung bị kiểm soát"]
    ART --> POST["Job hậu xử lý chạy với token/secret"]
    POST --> LEAK["Secret bị đọc hoặc gửi ra ngoài"]
    POST --> PUBLISH["Artifact không xác minh được publish/deploy"]
```

Job hậu xử lý có thể không chạy trực tiếp mã của pull request nhưng vẫn bị ảnh hưởng bởi dữ liệu mà mã đó tạo ra. Vì vậy, tách runner thôi chưa đủ; cần giới hạn cả quyền, dữ liệu đầu vào và hành động của job sau.

## 4. Nguyên tắc thiết kế quyền tối thiểu

Áp dụng các nguyên tắc sau cho từng job hậu xử lý:

- **Không cấp secret theo mặc định.** Nếu job chỉ tổng hợp báo cáo, không truyền token publish, khóa ký, cloud credential hoặc webhook secret vào job đó.
- **Cấp quyền token theo job.** Bắt đầu từ không có quyền hoặc quyền đọc tối thiểu; chỉ cấp quyền ghi đúng tài nguyên cho job thực sự cần ghi.
- **Giới hạn phạm vi secret.** Dùng secret riêng theo repository/environment và chỉ tham chiếu trong job cần sử dụng. Tránh khai báo secret ở cấp workflow nếu nhiều job không cần.
- **Tách danh tính.** Job build/test, job báo cáo, job ký và job deploy nên dùng danh tính khác nhau để một job bị xâm nhập không tự động có toàn bộ quyền của pipeline.
- **Dùng credential ngắn hạn.** Ưu tiên OIDC hoặc cơ chế liên kết danh tính; ràng buộc issuer, audience, subject, repository, ref, workflow và environment theo khả năng nhà cung cấp.
- **Cách ly môi trường thực thi.** Dùng runner mới cho job nhạy cảm, workspace riêng và không tái sử dụng trạng thái từ job có mức độ tin cậy thấp.
- **Giới hạn mạng.** Job phân tích báo cáo không cần truy cập mạng nội bộ hay endpoint metadata có thể cấp cloud credential.
- **Không tin output chỉ vì job trước thành công.** Kiểm tra schema, nguồn, SHA và digest của dữ liệu trước khi sử dụng.
- **Ghi audit.** Lưu job identity, quyền được cấp, artifact digest, kết quả kiểm tra và quyết định publish/deploy.

`needs` chỉ mô tả quan hệ phụ thuộc giữa job. Nó không phải một cơ chế xác minh độ tin cậy và không làm artifact từ job trước trở nên an toàn. Tương tự, một job có trạng thái `success` chỉ cho biết tiến trình kết thúc theo điều kiện của nó; không chứng minh nội dung do tiến trình tạo ra đáng tin.

## 5. Điều kiện chạy sau thành công, thất bại hoặc hủy

Job hậu xử lý thường dùng biểu thức điều kiện để chạy sau khi job chính kết thúc. Cần hiểu rõ mục đích của từng điều kiện:

| Điều kiện | Ý nghĩa khái quát | Cách dùng phù hợp |
|---|---|---|
| `success()` | Các dependency cần thiết đã thành công | Bước tiếp theo chỉ được chạy khi đầu vào đã qua điều kiện thành công. |
| `failure()` | Có dependency hoặc bước trước thất bại | Thu thập thông tin chẩn đoán hoặc tạo báo cáo thất bại, không tự động cấp quyền publish/deploy. |
| `cancelled()` | Workflow/job bị hủy | Dọn dẹp tài nguyên tạm trong phạm vi cho phép và ghi nhận trạng thái hủy. |
| `always()` | Biểu thức được đánh giá bất kể trạng thái trước đó | Dùng có chủ đích cho công việc cần chạy sau trạng thái thành công/thất bại; tránh khiến workflow tiếp tục không cần thiết khi đã hủy. |
| `!cancelled()` | Chưa bị hủy | Kết hợp với điều kiện khác khi cần chạy hậu xử lý sau thành công hoặc thất bại nhưng tôn trọng việc hủy. |

Với GitHub Actions, job có `needs` thường chịu điều kiện thành công mặc định. Nếu muốn job chạy sau khi dependency thất bại, cần biểu thức trạng thái như `always()` hoặc `failure()` một cách tường minh. Tuy nhiên, `always()` có thể khiến job tiếp tục ngay cả khi workflow bị hủy và có thể làm quy trình chờ lâu nếu tác vụ không kết thúc. Chỉ dùng nó cho tác vụ thực sự cần hoàn tất; với cleanup thông thường, cân nhắc `!cancelled()` và thời hạn chạy phù hợp.

Điều kiện trạng thái không được dùng làm security gate thay cho xác minh đầu vào. Ví dụ, `if: failure()` chỉ xác định rằng một phần công việc trước đó thất bại; nó không xác định artifact có an toàn để phân tích hoặc job có được phép đọc secret hay không.

### Mẫu job báo cáo không có secret

Ví dụ sau minh họa một job tổng hợp báo cáo sau khi test kết thúc. Các SHA trong ví dụ là chỗ giữ chỗ, phải thay bằng commit đầy đủ đã được kiểm tra. Job báo cáo không checkout source, không nhận secret và chỉ tải artifact báo cáo cụ thể:

```yaml
name: Test and summarize

on:
  pull_request:

permissions: {}

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<CHECKOUT_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./scripts/run-tests.sh
      - name: Upload test report
        if: ${{ always() }}
        uses: actions/upload-artifact@<UPLOAD_ARTIFACT_COMMIT_SHA>
        with:
          name: test-report
          path: reports/junit.xml
          if-no-files-found: ignore

  summarize:
    needs: [test]
    if: ${{ always() && !cancelled() }}
    runs-on: ubuntu-latest
    permissions: {}
    steps:
      - name: Download test report
        uses: actions/download-artifact@<DOWNLOAD_ARTIFACT_COMMIT_SHA>
        with:
          name: test-report
          path: incoming-report
      - name: Validate report metadata
        run: ./trusted-tools/validate-report --input incoming-report/junit.xml
```

Đây là cấu trúc minh họa, không phải workflow hoàn chỉnh cho mọi repository. `trusted-tools/validate-report` cần được cung cấp từ image hoặc action đã được quản lý và xác minh; không lấy công cụ xử lý từ pull request chưa tin cậy. Nếu job không có checkout, đường dẫn công cụ phải có sẵn trong runner image hoặc được lấy từ nguồn đã pin và xác minh. Nếu báo cáo không tồn tại khi test thất bại sớm, job phải xử lý trường hợp thiếu file một cách an toàn.

Trong workflow thực tế, cần kiểm tra cú pháp và quyền artifact của nền tảng. Việc đặt `permissions: {}` làm rõ rằng job không cần quyền `GITHUB_TOKEN`; nếu một action cụ thể yêu cầu quyền bổ sung, chỉ cấp quyền tối thiểu đã được xác nhận. Không tăng quyền rộng chỉ để làm cho workflow chạy qua.

## 6. Giới hạn truy cập secret trong job hậu xử lý

Secret có thể được đưa vào job qua nhiều con đường: khai báo `env`, tham chiếu secret context, truyền vào reusable workflow, cấp thông qua environment, nhận credential qua OIDC hoặc được action lấy từ secret manager. Cần kiểm kê tất cả đường truyền thay vì chỉ tìm chuỗi `secrets.` trong YAML.

### Không khai báo secret ở phạm vi rộng

Tránh khai báo secret ở cấp workflow nếu chỉ một job cần. Không dùng `secrets: inherit` cho reusable workflow khi workflow con chỉ cần một hoặc hai secret cụ thể. Truyền từng secret cần thiết bằng tên rõ ràng; không đưa secret vào output, artifact, cache, command-line argument hoặc file log.

Ví dụ truyền secret có phạm vi hẹp cho một reusable workflow đã được pin:

```yaml
jobs:
  notify_release:
    if: ${{ github.ref == 'refs/heads/main' }}
    uses: org/secure-workflows/.github/workflows/notify.yml@<FULL_COMMIT_SHA>
    secrets:
      notification_token: ${{ secrets.RELEASE_NOTIFICATION_TOKEN }}
```

Ví dụ chỉ minh họa cách truyền một secret cụ thể. Điều kiện nhánh ở đây chưa đủ để bảo vệ production nếu repository không bảo vệ nhánh, workflow hoặc danh tính gọi. Reusable workflow cần được quản lý, review và pin theo commit SHA; token phải có phạm vi chỉ gửi thông báo.

### Tách secret theo mục đích

| Mục đích | Job phù hợp | Giới hạn nên áp dụng |
|---|---|---|
| Gửi thông báo | Job notify | Token chỉ gửi thông báo vào một kênh hoặc một ứng dụng; không có quyền đọc repository nếu không cần. |
| Ghi kết quả scan | Job upload scan result | Token chỉ ghi kết quả vào dự án tương ứng; không có quyền merge hoặc release. |
| Ký artifact | Job sign | Quyền sử dụng khóa ký chỉ cho digest đã xác minh; ưu tiên dịch vụ ký có audit và credential ngắn hạn. |
| Publish package | Job publish | Token ghi giới hạn theo package/registry; chỉ chạy từ revision và workflow được phép phát hành. |
| Deploy | Job deploy | Danh tính riêng cho từng environment; yêu cầu approval, OIDC claim và quyền tài nguyên giới hạn. |

Job tổng hợp báo cáo hoặc thu thập log khi thất bại thường không cần bất kỳ secret nào. Nếu công cụ báo cáo yêu cầu token, hãy xác định chính xác API và hành động cần thực hiện, rồi cấp token chỉ có quyền đó.

### Bảo vệ OIDC và environment credential

OIDC giúp tránh lưu cloud key dài hạn trong repository, nhưng token vẫn là credential có thể bị lạm dụng trong thời gian hiệu lực. Cấu hình trust policy để chỉ chấp nhận đúng repository, workflow, ref và environment. Không cấp quyền cloud chỉ dựa trên một claim quá rộng như tên tổ chức nếu nhiều repository có mức tin cậy khác nhau.

Với production, dùng environment protection hoặc cơ chế phê duyệt tương đương. Chỉ job deploy có thể yêu cầu environment đó; job báo cáo không nên tham chiếu environment secret production. Nếu một job cần vừa báo cáo vừa deploy, hãy tách thành hai job để giới hạn thời gian và phạm vi tồn tại của credential.

## 7. Kiểm soát artifact khi chuyển giữa các job

Artifact có thể là báo cáo, package, binary, image hoặc archive. Job hậu xử lý nên nhận đúng artifact cần thiết thay vì tải toàn bộ đầu ra của workflow. Hãy giới hạn danh sách đường dẫn khi upload và chỉ định tên artifact cụ thể khi download.

### Khi upload

- Chỉ upload các tệp báo cáo hoặc đầu ra được yêu cầu; không upload toàn bộ workspace, thư mục home, thư mục tạm hoặc thư mục chứa credential.
- Loại trừ `.env`, file cấu hình chứa token, private key, credential helper, log debug nhạy cảm và dữ liệu test thật.
- Kiểm tra đường dẫn và nội dung trước khi upload; tránh để script do pull request kiểm soát tự chọn đường dẫn tùy ý.
- Đặt retention phù hợp với mục đích; báo cáo tạm không cần lưu lâu như artifact phát hành.
- Tạo digest hoặc dùng cơ chế định danh bất biến của registry/artifact service để liên kết đầu ra với run và commit.
- Không dùng chung tên artifact dễ ghi đè giữa các lần chạy hoặc giữa các mức độ tin cậy; gắn tên với run ID/commit khi nền tảng yêu cầu.

### Khi download và phân tích

- Chỉ tải artifact từ workflow, repository, run ID và ref được phép.
- Kiểm tra digest, kích thước, số lượng file, định dạng và schema trước khi parse.
- Giải nén vào thư mục riêng, không có file nhạy cảm; từ chối đường dẫn tuyệt đối, `..`, symlink hoặc hardlink vượt phạm vi.
- Không `source`, `eval`, import module hoặc chạy script từ artifact chưa được xác minh.
- Parse bằng công cụ được cập nhật, chạy trong môi trường cách ly và giới hạn CPU, bộ nhớ, thời gian cũng như kích thước đầu vào.
- Làm sạch nội dung trước khi hiển thị trong log, HTML report, issue hoặc chat; tránh markup injection và log forging.
- Xóa dữ liệu tạm theo chính sách sau khi hoàn tất.

### Xác minh nguồn gốc trước khi promote

Nếu artifact hậu xử lý được chuyển tới registry phát hành hoặc production, cần xác minh ít nhất:

1. Repository và commit SHA nguồn có nằm trong phạm vi phát hành không?
2. Workflow và builder tạo artifact có phải danh tính được phê duyệt không?
3. Digest hiện tại có khớp digest được ghi trong attestation hoặc manifest không?
4. Chữ ký có hợp lệ và danh tính ký có được policy cho phép không?
5. SBOM và kết quả security gate có gắn với đúng digest không?
6. Có approval và environment protection cần thiết không?

Một job hậu xử lý báo cáo không nên có quyền promote artifact. Nếu cần promote, tạo job riêng có điều kiện rõ ràng, credential riêng và bằng chứng xác minh độc lập.

## 8. Reusable workflow, action và hook hậu xử lý

Reusable workflow và action giúp chia sẻ quy trình, nhưng cũng là mã được thực thi trong ngữ cảnh của caller. Khi một job có secret gọi reusable workflow, các bước bên trong có thể sử dụng secret được truyền vào và token của job theo quyền được cấp. Một action bên thứ ba trong job cũng có thể đọc dữ liệu môi trường mà job cho phép truy cập.

Các nguyên tắc kiểm soát:

- Pin action và reusable workflow bên ngoài theo commit SHA đầy đủ; quản lý cập nhật qua review và quy trình nâng phiên bản.
- Chỉ dùng action từ nguồn được phê duyệt trong job có secret, quyền ghi hoặc credential production.
- Kiểm tra cả phần `main` lẫn hook `post`/cleanup của action; hook hậu xử lý vẫn là mã chạy trong job.
- Truyền secret tường minh, tránh `secrets: inherit` nếu không cần toàn bộ secret của caller.
- Đặt `permissions` tại workflow và thu hẹp tại từng job; không dựa vào quyền mặc định của tổ chức.
- Không để action nhận dữ liệu do pull request kiểm soát rồi thực thi như lệnh, đường dẫn hoặc cấu hình có quyền.
- Theo dõi repository nguồn, chủ sở hữu, quyền của app và lịch sử phát hành của action dùng chung.

Với reusable workflow thực hiện ký hoặc deploy, nên tách repository quản lý workflow khỏi repository ứng dụng nếu mô hình quản trị yêu cầu. Quyền sửa workflow dùng chung phải chặt chẽ, và caller cần pin đúng phiên bản đã được duyệt. Chỉ pin tag có thể thay đổi không tạo ra bảo đảm bất biến.

## 9. Tách job báo cáo khỏi job phát hành và triển khai

Một thiết kế dễ kiểm toán là chia pipeline thành các miền quyền riêng:

| Miền | Ví dụ job | Đầu vào được phép | Quyền mặc định |
|---|---|---|---|
| Kiểm tra mã | Build, test, lint, scan | Source và dependency của revision đang kiểm tra | Token đọc; không secret production; runner cách ly. |
| Hậu xử lý báo cáo | Tổng hợp test, upload report, thông báo trạng thái | Báo cáo đã giới hạn và metadata đã kiểm tra | Không có token ghi; không secret; chỉ đọc artifact cụ thể. |
| Xác minh phát hành | Kiểm tra digest, chữ ký, provenance, SBOM và policy | Artifact từ nguồn được phép | Quyền đọc artifact và bằng chứng; không quyền deploy. |
| Ký/publish | Ký digest, publish package | Artifact đã qua gate và nguồn đã xác minh | Credential ngắn hạn, quyền ký/publish giới hạn. |
| Deploy | Triển khai environment đích | Artifact digest đã xác minh và approval | Danh tính deploy riêng, quyền theo environment và audit. |

Ví dụ dưới đây minh họa một job phát hành riêng chỉ chạy từ nhánh được bảo vệ. Trong thực tế, cần xác minh trạng thái bảo vệ bằng policy của nền tảng và ràng buộc OIDC ở phía cloud; điều kiện chuỗi `github.ref` chỉ là một lớp kiểm tra bổ sung.

```yaml
jobs:
  verify_release:
    if: ${{ github.ref == 'refs/heads/main' }}
    needs: [build, security_gate]
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify artifact provenance and digest
        run: ./trusted-tools/verify-release --run-id "${{ github.run_id }}"

  deploy_production:
    needs: [verify_release]
    environment: production
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Deploy verified digest
        run: ./trusted-tools/deploy-by-digest
```

Các công cụ `verify-release` và `deploy-by-digest` phải đến từ image hoặc nguồn đã được quản lý; không lấy script từ artifact chưa tin cậy. Cần truyền digest đã xác minh giữa job bằng một cơ chế có tính toàn vẹn và kiểm tra lại ở job deploy. `id-token: write` chỉ cho phép yêu cầu OIDC token; trust policy phía cloud vẫn phải ràng buộc đúng workflow, ref và environment. Job deploy cần quyền tài nguyên cụ thể, không phải quyền quản trị cloud rộng.

Không nên gộp tổng hợp báo cáo, ký, publish và deploy vào một job chỉ để giảm số bước. Khi một công cụ xử lý báo cáo bị khai thác, quyền của job kết hợp có thể cho phép kẻ tấn công sử dụng luôn credential phát hành.

## 10. Dữ liệu điều khiển, job output và thông báo

Job hậu xử lý thường dùng output từ job trước để quyết định file nào cần tải, báo cáo nào cần gửi hoặc resource nào cần xóa. Những output này cần được xem như đầu vào chưa tin cậy nếu job nguồn thực thi mã do người dùng kiểm soát.

Không dùng giá trị output để:

- Tạo lệnh shell bằng cách nối chuỗi.
- Chọn secret name, environment hoặc runner group tùy ý.
- Xây dựng đường dẫn file mà không chuẩn hóa và kiểm tra phạm vi.
- Chọn repository, package registry hoặc cloud resource ngoài allowlist.
- Quyết định bỏ qua security gate hoặc chuyển thẳng tới production.

Hãy xác thực kiểu và miền giá trị. Ví dụ, trạng thái test chỉ nên là một trong các giá trị đã định nghĩa; tên environment chỉ được chọn từ allowlist; digest phải khớp định dạng và được tra cứu từ nguồn artifact đáng tin cậy. Nếu output không hợp lệ hoặc thiếu, job cần dừng hành động nhạy cảm và ghi nhận lý do.

Khi gửi thông báo, chỉ đưa thông tin cần thiết như trạng thái, commit SHA và liên kết tới báo cáo được kiểm soát quyền. Không đưa raw log hoặc nội dung artifact vào chat công khai. Nếu tiêu đề pull request, tên branch hoặc nội dung lỗi được hiển thị trong HTML/Markdown, cần mã hóa theo ngữ cảnh để tránh chèn markup hoặc giả mạo log.

## 11. Xử lý cleanup và thu thập dữ liệu khi thất bại

Cleanup và thu thập log khi thất bại là các tác vụ hữu ích, nhưng thường chạy trong thời điểm pipeline đã có lỗi hoặc bị hủy. Cần giới hạn hành động để không biến cleanup thành quyền xóa rộng hoặc kênh rò rỉ dữ liệu.

### Cleanup tài nguyên tạm

- Chỉ xóa tài nguyên có nhãn hoặc ID được tạo bởi đúng run; xác minh owner, project và thời gian tồn tại.
- Không nhận tên resource tùy ý từ artifact hoặc output do mã không tin cậy tạo ra.
- Cấp quyền xóa trong project/scope tạm riêng, không dùng credential quản trị toàn bộ cloud account.
- Làm cho thao tác idempotent để chạy lặp lại không gây tác động ngoài dự kiến.
- Ghi log resource đã xử lý và kết quả; không in credential hoặc dữ liệu nhạy cảm.
- Dùng timeout và giới hạn số lần thử; không để `always()` giữ workflow chạy vô hạn khi bị hủy.

### Thu thập log và dump

- Chỉ thu thập file cần thiết; không đóng gói toàn bộ workspace hoặc thư mục home.
- Lọc secret, access token, private key, cookie, dữ liệu cá nhân và dữ liệu test thật trước khi upload.
- Giới hạn người có thể đọc artifact chẩn đoán và đặt retention ngắn theo mục đích điều tra.
- Không cấp token production cho job chỉ để tải log lên hệ thống lưu trữ.
- Khi không thể bảo đảm log đã được lọc, giữ nó trong kho riêng có kiểm soát truy cập và quy trình phê duyệt.

Một job chạy sau `failure()` có thể xử lý báo cáo lỗi nhưng không nên tự động chuyển artifact thất bại sang luồng phát hành. Nếu một security gate thất bại, job hậu xử lý chỉ nên ghi lại kết quả, tạo bằng chứng và thông báo cho người chịu trách nhiệm.

## 12. Kiểm thử và giám sát quyền của job hậu xử lý

Quyền tối thiểu cần được kiểm tra trên cấu hình lẫn hành vi thực tế. Việc đọc YAML và thấy `permissions: {}` chưa đủ nếu job vẫn nhận secret qua environment, reusable workflow, action hoặc credential từ runner image.

Các bước đánh giá:

1. Liệt kê job có điều kiện `always()`, `failure()`, `cancelled()` hoặc chạy sau một job khác.
2. Tìm các action có hook `post`, reusable workflow và script cleanup/report.
3. Liệt kê secret context, environment secret, OIDC permission, token và credential có thể được job nhận.
4. Liệt kê artifact/output/cache mà job đọc, ghi hoặc chuyển tiếp.
5. Xác minh runner group, workspace, mạng và quyền file của từng job.
6. Kiểm tra điều kiện phát hành có gắn với revision, approval, security gate và provenance không.
7. Thực hiện thử nghiệm âm tính trong môi trường an toàn để xác nhận job không thể đọc secret hoặc ghi tài nguyên ngoài phạm vi.

### Các thử nghiệm âm tính hữu ích

| Thử nghiệm | Kết quả mong đợi |
|---|---|
| Job báo cáo cố đọc một secret không được cấp | Không có biến/credential đó; job không thể lấy secret qua environment hoặc OIDC. |
| Artifact chứa `../` hoặc symlink ngoài thư mục | Bộ kiểm tra từ chối trước khi giải nén hoặc xử lý. |
| Artifact chứa script độc hại hoặc file thực thi | Job báo cáo không chạy nội dung artifact. |
| Job hậu xử lý nhận tên branch có ký tự shell | Giá trị được xử lý như dữ liệu; không phát sinh lệnh bổ sung. |
| Job test thất bại và tạo báo cáo không hợp lệ | Job báo cáo có thể ghi nhận lỗi parse, không được chuyển sang publish/deploy. |
| Workflow bị hủy giữa chừng | Cleanup dừng trong thời hạn quy định; không cấp thêm quyền hoặc tiếp tục phát hành. |
| Job báo cáo gọi API ghi package | Bị từ chối do token không có quyền ghi. |
| Artifact có digest khác với provenance | Security gate từ chối promote/deploy và lưu bằng chứng. |

Theo dõi các chỉ số như số job hậu xử lý có secret, số job có quyền ghi, số action chưa pin SHA, số artifact được tải từ workflow không tin cậy, tỷ lệ job chạy với quyền rộng và số lần security gate bị bỏ qua. Đặt chủ sở hữu và thời hạn xử lý cho từng sai lệch.

## 13. Checklist giới hạn công việc hậu xử lý

- [ ] Đã liệt kê job hậu xử lý, cleanup và hook `post` của action.
- [ ] Mỗi job có mục đích, đầu vào, đầu ra và chủ sở hữu rõ ràng.
- [ ] Job báo cáo/cleanup không nhận secret, token ghi, khóa ký hoặc credential production nếu không cần.
- [ ] Quyền token được đặt ở mức tối thiểu tại từng job; reusable workflow chỉ nhận secret cụ thể.
- [ ] Job hậu xử lý chạy trên runner/workspace cách ly và không kế thừa trạng thái không tin cậy từ job trước.
- [ ] Artifact được upload theo danh sách đường dẫn rõ ràng; không chứa secret hoặc toàn bộ workspace.
- [ ] Artifact được xác minh nguồn, digest, kích thước, schema và cấu trúc trước khi parse hoặc giải nén.
- [ ] Không thực thi script, binary hoặc package từ artifact chưa được xác minh.
- [ ] Output, tên branch, tên file và payload được kiểm tra trước khi dùng trong shell, đường dẫn hoặc thông báo.
- [ ] `always()`, `failure()` và `cancelled()` được dùng có chủ đích, có timeout và không mở đường cho publish/deploy sau gate thất bại.
- [ ] Publish, ký và deploy nằm trong job riêng, dùng credential riêng, approval và provenance check.
- [ ] Có thử nghiệm âm tính chứng minh job không đọc secret và không ghi tài nguyên ngoài phạm vi.
- [ ] Log, artifact chẩn đoán và bằng chứng được lọc, giới hạn truy cập và có retention phù hợp.

Nếu một mục chưa đạt, hãy ghi rõ job, quyền hiện tại, nguồn dữ liệu, đường tấn công có thể xảy ra, chủ sở hữu và biện pháp cần hoàn thành trước khi cấp thêm quyền.

## Kết luận

Job hậu xử lý thường nhận dữ liệu do job trước tạo ra và có thể chạy ngay cả khi build hoặc test thất bại. Vì vậy, chúng phải được thiết kế như một ranh giới tin cậy riêng: chỉ đọc artifact cần thiết, xử lý đầu vào như dữ liệu không tin cậy, không nhận secret theo mặc định và không có quyền publish/deploy nếu không thực hiện chức năng đó. Khi quyền token, secret, runner, artifact và điều kiện chạy được tách theo từng mục đích, pipeline có thể thu thập báo cáo và dọn dẹp an toàn mà không biến công việc hậu xử lý thành đường nâng quyền.
