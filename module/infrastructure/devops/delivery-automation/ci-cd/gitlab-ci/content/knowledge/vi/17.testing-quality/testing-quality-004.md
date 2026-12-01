# Kiểm tra định dạng, phân tích tĩnh và chất lượng mã nguồn

Bài học thuộc chương **Kiểm thử và chất lượng** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trước khi chạy ứng dụng hoặc đưa thay đổi vào nhánh chính, nhóm phát triển cần kiểm tra mã nguồn có tuân theo quy ước trình bày, có vi phạm quy tắc lập trình và có dấu hiệu lỗi hoặc rủi ro có thể phát hiện bằng phân tích tự động hay không. GitLab CI/CD có thể chạy các công cụ này mỗi khi có merge request hoặc push commit, trả kết quả trực tiếp về pipeline và giúp nhóm áp dụng cùng một tiêu chuẩn cho mọi thay đổi.

Ba lớp kiểm tra thường được kết hợp là **format check**, **lint** và **static analysis**. Chúng bổ trợ cho nhau nhưng kiểm tra các khía cạnh khác nhau. Format check kiểm tra cách trình bày; lint phát hiện vi phạm quy tắc mã nguồn; static analysis phân tích cấu trúc và luồng chương trình để tìm lỗi tiềm ẩn, vấn đề chất lượng hoặc rủi ro bảo mật mà không cần chạy ứng dụng theo kịch bản kiểm thử.

## 1. Phân biệt format check, lint và static analysis

| Lớp kiểm tra | Câu hỏi chính | Ví dụ phát hiện | Công cụ thường dùng |
| --- | --- | --- | --- |
| Format check | Mã có được trình bày thống nhất theo quy tắc của dự án không? | Sai indent, dấu nháy, xuống dòng, thứ tự format | Prettier, Black, gofmt, google-java-format |
| Lint | Mã có vi phạm quy tắc cú pháp, phong cách hoặc cách sử dụng API không? | Biến không dùng, import thừa, biểu thức đáng ngờ, quy tắc style bị vi phạm | ESLint, Ruff, Pylint, Checkstyle |
| Static analysis | Có lỗi tiềm ẩn hoặc mẫu mã rủi ro khi phân tích mà không chạy ứng dụng không? | Null dereference, resource leak, injection pattern, lỗi luồng dữ liệu | Semgrep, SpotBugs, SonarQube, CodeQL |

Một số công cụ có thể đảm nhiệm nhiều vai trò. ESLint vừa kiểm tra quy tắc style vừa phát hiện các mẫu mã có khả năng gây lỗi; SonarQube kết hợp nhiều loại phân tích và báo cáo chất lượng. Vì vậy, hãy phân biệt theo mục tiêu và kết quả mà nhóm muốn kiểm soát, không chỉ theo tên công cụ.

Các lớp này không thay thế unit test hoặc integration test. Một chương trình có thể được format đúng, lint sạch và không có cảnh báo static analysis nhưng vẫn tính sai kết quả nghiệp vụ. Ngược lại, test có thể thành công dù mã nguồn khó đọc hoặc chứa một số vấn đề bảo trì. Pipeline chất lượng tốt thường kết hợp kiểm tra mã nguồn với kiểm thử tự động.

## 2. Kiểm tra định dạng mã nguồn

Formatter tự động sắp xếp lại mã theo một bộ quy tắc đã định nghĩa, ví dụ indent, khoảng trắng, dấu phẩy, dấu nháy và cách xuống dòng. Trong CI, mục tiêu thường là xác minh mã đã được format trước khi merge.

Điểm quan trọng là job CI nên chạy chế độ **check** hoặc **dry run**. Nếu formatter tự sửa file trong pipeline, workspace của Runner có thể khác với commit mà reviewer đã xem. Việc sửa tự động trong CI cũng không cập nhật commit của người đóng góp; pipeline có thể xanh dù repository vẫn chứa nội dung chưa chuẩn hóa.

Ví dụ với Prettier:

```bash
# Kiểm tra, không sửa file
npx prettier --check "src/**/*.{js,ts,json,css,md,yml}"

# Chạy tại máy phát triển để tự sửa định dạng
npx prettier --write "src/**/*.{js,ts,json,css,md,yml}"
```

`--check` trả kết quả khác `0` nếu có file chưa đúng định dạng, giúp GitLab đánh dấu job thất bại. `--write` dùng ở môi trường phát triển để áp dụng thay đổi rồi commit lại.

Quy tắc formatter nên được lưu trong repository, ví dụ `.prettierrc`, `.editorconfig` hoặc cấu hình tương ứng của ngôn ngữ. Khi mọi thành viên và CI dùng cùng một cấu hình, diff trong merge request sẽ tập trung vào thay đổi logic thay vì khác biệt trình bày.

### Các điểm cần thống nhất

- Encoding, thường là UTF-8.
- Kiểu xuống dòng, chẳng hạn LF.
- Indentation và độ rộng dòng.
- Dấu nháy, dấu phẩy cuối dòng và dấu chấm phẩy nếu ngôn ngữ có hỗ trợ.
- File hoặc thư mục được bỏ qua qua `.prettierignore`, `.gitignore` hay cấu hình công cụ.
- Phiên bản formatter và file cấu hình để tránh kết quả khác nhau giữa máy cá nhân và Runner.

Không nên format lại toàn bộ repository trong cùng merge request với một thay đổi logic lớn nếu không cần thiết. Một thay đổi format diện rộng làm diff khó review và khó truy tìm nguyên nhân regression. Có thể thực hiện một commit riêng để chuẩn hóa trước khi đưa thay đổi chức năng vào.

## 3. Lint: áp dụng quy tắc mã nguồn nhất quán

Linter đọc mã nguồn và kiểm tra theo tập quy tắc. Tùy công cụ, các quy tắc có thể phát hiện lỗi dễ thấy, cách dùng API không an toàn, biến hoặc import không cần thiết, cấu trúc khó bảo trì và quy ước của nhóm.

Ví dụ với ESLint:

```bash
# Kiểm tra mã JavaScript/TypeScript theo cấu hình của project
npx eslint "src/**/*.{js,ts}"

# Có thể yêu cầu warning cũng làm job thất bại
npx eslint --max-warnings=0 "src/**/*.{js,ts}"
```

ESLint đọc cấu hình trong repository, ví dụ `eslint.config.js` hoặc cấu hình được project hỗ trợ. Lệnh `--max-warnings=0` làm pipeline nghiêm ngặt hơn: chỉ cần có warning cũng trả trạng thái thất bại. Hãy áp dụng khi nhóm đã thống nhất quy tắc và xử lý được các cảnh báo hiện có.

Với các ngôn ngữ khác, có thể chọn công cụ tương ứng:

| Ngôn ngữ | Ví dụ linter/formatter | Lệnh kiểm tra minh họa |
| --- | --- | --- |
| JavaScript/TypeScript | ESLint, Prettier | `npx eslint src/` và `npx prettier --check src/` |
| Python | Ruff, Black | `ruff check .` và `black --check .` |
| Java | Checkstyle, PMD | Chạy goal/plugin tương ứng trong Maven hoặc task Gradle đã cấu hình |
| Go | gofmt, golangci-lint | `gofmt -l .` và `golangci-lint run` |
| Shell | ShellCheck | `shellcheck scripts/*.sh` |
| YAML | yamllint | `yamllint .gitlab-ci.yml` |

Các lệnh trên giả định công cụ và cấu hình đã được cài đặt trong môi trường. Đối với dự án nhiều ngôn ngữ, hãy chia job theo công cụ hoặc image phù hợp để lỗi của một hệ sinh thái không làm khó việc chẩn đoán phần còn lại.

## 4. Static analysis: tìm lỗi tiềm ẩn mà không chạy ứng dụng

Static analysis phân tích mã nguồn, bytecode hoặc cấu trúc dữ liệu để phát hiện các vấn đề có thể không được test thông thường bao phủ. Công cụ có thể xem xét đường đi dữ liệu, điều kiện, luồng điều khiển, cách quản lý tài nguyên và các mẫu mã thường liên quan đến lỗi bảo mật.

Ví dụ các nhóm phát hiện:

- **Bug:** nhánh điều kiện không thể xảy ra, giá trị null không được xử lý, lỗi so sánh hoặc phép toán đáng ngờ.
- **Code smell:** hàm quá dài, độ phức tạp cao, mã trùng lặp hoặc phụ thuộc chặt.
- **Security hotspot/vulnerability pattern:** dữ liệu đầu vào đi vào câu truy vấn hoặc lệnh hệ thống mà không được xử lý phù hợp.
- **Resource handling:** file, socket, database connection hoặc lock không được giải phóng đúng cách.
- **Dependency/configuration issue:** cách gọi API hoặc cấu hình có thể dẫn đến hành vi không an toàn.

Ví dụ chạy Semgrep trên repository:

```bash
semgrep scan --config auto --error .
```

`--config auto` yêu cầu Semgrep chọn bộ quy tắc phù hợp theo repository và có thể cần kết nối tới registry tùy cấu hình. `--error` khiến phát hiện theo chính sách scan được trả thành mã thoát lỗi để CI có thể chặn pipeline. Với môi trường cần kết quả tái lập, hãy pin phiên bản công cụ và cố định rule pack hoặc lưu bộ quy tắc đã được review trong repository.

Với Java, SpotBugs có thể phân tích bytecode để tìm một số mẫu lỗi; PMD và Checkstyle kiểm tra các quy tắc mã nguồn; SonarQube/SonarScanner có thể tổng hợp bug, vulnerability, code smell và quality gate. Mỗi công cụ có phạm vi riêng, nên hãy chọn theo rủi ro và ngôn ngữ của project thay vì bật thật nhiều công cụ có quy tắc trùng lặp.

## 5. Quality gate: điều kiện để thay đổi được chấp nhận

Quality gate là tập điều kiện mà dự án yêu cầu trước khi cho phép thay đổi tiếp tục đến bước hợp nhất hoặc phát hành. Một gate có thể bao gồm:

- Format check không còn file sai chuẩn.
- Lint không có error; warning có thể được giới hạn theo ngưỡng.
- Static analysis không có phát hiện mức nghiêm trọng vượt chính sách.
- Không tăng số bug hoặc vulnerability mới so với baseline.
- Coverage hoặc các chỉ số chất lượng đạt ngưỡng do dự án đặt ra.
- Các job kiểm thử bắt buộc đều thành công.

Không phải mọi dự án cần cùng một ngưỡng. Hệ thống xử lý dữ liệu nhạy cảm có thể yêu cầu kiểm soát bảo mật chặt hơn ứng dụng nội bộ thử nghiệm. Ngưỡng cần được nhóm thống nhất, giải thích rõ và duy trì ổn định để người phát triển biết điều kiện cần đáp ứng.

Trong GitLab, một job thất bại thường làm pipeline thất bại và có thể được cấu hình thành required status check trước khi merge. Không đặt `allow_failure: true` cho job chất lượng bắt buộc, trừ khi dự án chủ đích cho phép pipeline tiếp tục trong một giai đoạn chuyển đổi. Nếu job là advisory, cần ghi rõ điều đó để reviewer không hiểu nhầm kết quả xanh là đã qua quality gate đầy đủ.

## 6. Quản lý baseline và cảnh báo false positive

Khi đưa static analysis vào một repository đã tồn tại lâu, công cụ có thể báo hàng trăm hoặc hàng nghìn phát hiện cũ. Nếu chặn mọi merge request ngay lập tức, nhóm có thể mất khả năng phân biệt vấn đề mới với nợ kỹ thuật trước đó.

Một cách triển khai thực tế là thiết lập baseline:

1. Chạy công cụ trên nhánh chính để thu thập trạng thái phát hiện hiện tại.
2. Phân loại vấn đề theo mức nghiêm trọng và khả năng khai thác hoặc ảnh hưởng.
3. Đặt chính sách không cho phát sinh thêm lỗi nghiêm trọng mới trong merge request.
4. Tạo backlog xử lý các phát hiện cũ theo ưu tiên và thời hạn.
5. Mở rộng dần quality gate khi chất lượng nền được cải thiện.

False positive là phát hiện của công cụ nhưng không phản ánh lỗi thực tế trong ngữ cảnh cụ thể. Không nên tắt toàn bộ rule chỉ vì một cảnh báo sai. Hãy xác minh bằng mã nguồn và luồng dữ liệu, sau đó dùng cơ chế suppression/ignore được công cụ hỗ trợ với lý do rõ ràng, phạm vi hẹp và người chịu trách nhiệm.

Mỗi ngoại lệ nên ghi nhận:

- Rule hoặc finding được miễn trừ.
- File/dòng hoặc phạm vi áp dụng.
- Lý do xác định là false positive hoặc chấp nhận rủi ro.
- Người review và thời hạn xem xét lại nếu ngoại lệ chỉ có hiệu lực tạm thời.

Không dùng suppression để che cảnh báo mà chưa điều tra. Các ngoại lệ cũ cần được rà soát khi mã thay đổi, dependency được nâng cấp hoặc công cụ cập nhật rule.

## 7. Tổ chức quality stage trong GitLab CI/CD

Một pipeline có thể dành riêng stage `quality` để chạy formatter, linter và static analyzer trước hoặc song song với các job test. Việc tách job giúp log rõ ràng và có thể chạy song song trên Runner.

Ví dụ với project Node.js đã khai báo Prettier và ESLint trong `devDependencies`:

```yaml
stages:
  - quality
  - test
  - build

default:
  image: node:22-alpine
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/

format_check:
  stage: quality
  script:
    - npm ci --cache .npm --prefer-offline
    - npx prettier --check "src/**/*.{js,ts,json,css,md,yml}"

lint:
  stage: quality
  script:
    - npm ci --cache .npm --prefer-offline
    - npx eslint "src/**/*.{js,ts}"

unit_tests:
  stage: test
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

build_app:
  stage: build
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

Luồng trên có một số đặc điểm:

1. `format_check` chỉ xác minh định dạng và không sửa file trong workspace CI.
2. `lint` kiểm tra quy tắc mã nguồn theo cấu hình ESLint của project.
3. Hai job cùng thuộc stage `quality` nên GitLab có thể chạy song song nếu đủ Runner.
4. Stage `test` chỉ bắt đầu sau khi stage `quality` hoàn tất thành công theo luồng stage mặc định.
5. `build_app` chạy sau test và lưu thư mục `dist/` thành artifact.

Ví dụ dùng `default` để chia sẻ image và cache. Mỗi job vẫn chạy `npm ci` trong workspace riêng. Cache có thể giúp giảm thời gian tải dependency, nhưng không thay thế việc cài đặt đúng dependency hoặc artifact đầu ra. Trong project lớn, có thể tạo image CI đã chứa công cụ để giảm thời gian cài đặt, miễn là image được cập nhật và pin phiên bản phù hợp.

## 8. Thêm static analysis vào quality stage

Với công cụ static analysis, nên tách job riêng để kiểm soát phiên bản, rule set và điều kiện thất bại. Ví dụ minh họa lệnh Semgrep trong một job dùng image đã được nhóm phê duyệt:

```yaml
static_analysis:
  stage: quality
  image:
    name: semgrep/semgrep:1.99.0
    entrypoint: [""]
  script:
    - semgrep scan --config auto --error .
```

Phiên bản image trong ví dụ chỉ là phiên bản minh họa; dự án cần chọn phiên bản đang được hỗ trợ, kiểm tra tương thích và pin phiên bản đã phê duyệt. Nếu rule pack lấy từ registry, cần cân nhắc khả năng kết nối mạng, độ ổn định của rule set và việc cố định cấu hình để kết quả giữa các lần chạy có thể so sánh.

Nếu công cụ hỗ trợ xuất báo cáo, có thể lưu file kết quả bằng `artifacts:paths` hoặc khai báo loại report mà GitLab hỗ trợ. Không phải mọi định dạng output của công cụ đều tự động được GitLab diễn giải; hãy kiểm tra schema report trước khi dùng `artifacts:reports`.

## 9. Chọn khi nào chạy quality checks

Không nhất thiết mọi kiểm tra đều phải chạy với cùng tần suất. Có thể phân chia theo tốc độ và mức độ tốn tài nguyên:

| Thời điểm | Kiểm tra phù hợp | Mục tiêu |
| --- | --- | --- |
| Mỗi commit/merge request | Format check, lint, unit test nhanh | Phản hồi sớm cho người phát triển |
| Trước khi merge vào nhánh chính | Static analysis theo rule bắt buộc, quality gate | Ngăn lỗi mới hoặc rủi ro nghiêm trọng đi vào nhánh chính |
| Theo lịch hoặc nightly | Scan sâu, phân tích toàn repository, kiểm tra dependency đầy đủ | Phát hiện vấn đề không cần chặn mọi commit |
| Trước release | Quality gate đầy đủ, kiểm tra bảo mật và xác minh artifact | Tăng độ tin cậy của bản phát hành |

Nếu dùng `rules`, hãy bảo đảm các job bắt buộc vẫn xuất hiện trong merge request pipeline và nhánh mặc định. Tránh điều kiện khiến job chất lượng bị bỏ qua trên loại pipeline cần kiểm soát. Với job scan chạy theo lịch, có thể dùng `CI_PIPELINE_SOURCE == "schedule"` để phân biệt nguồn pipeline.

## 10. Tối ưu tốc độ và tính tái lập

Quality checks có thể làm pipeline chậm nếu cài dependency hoặc tải rule set ở mọi job. Một số cách tối ưu:

- Dùng lockfile và `npm ci`, `pip install` theo lock/constraints hoặc cơ chế tương ứng để cài đúng phiên bản dependency.
- Dùng cache cho dependency có thể tái tạo, nhưng không cache đầu ra kiểm tra theo cách khiến kết quả cũ bị sử dụng nhầm.
- Pin image và phiên bản formatter/linter/analyzer để kết quả không thay đổi bất ngờ.
- Chỉ phân tích các file liên quan khi công cụ hỗ trợ đáng tin cậy; vẫn giữ một lần scan toàn bộ theo lịch hoặc trước release.
- Chạy các job độc lập song song trong cùng stage.
- Tận dụng artifact/report để tránh chạy lại công cụ chỉ nhằm chuyển kết quả sang bước sau.
- Đo thời gian từng job và tối ưu dựa trên số liệu thay vì bỏ qua các kiểm tra quan trọng.

Kết quả quality check chỉ có thể so sánh tốt khi đầu vào, phiên bản công cụ và rule set được kiểm soát. Nếu công cụ tự tải rule mới mỗi lần chạy, số lượng cảnh báo có thể thay đổi dù mã nguồn không đổi. Với gate bắt buộc, hãy cố định phiên bản hoặc lưu cấu hình rule đã được review.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Format check thất bại trên CI nhưng máy cá nhân pass | Khác phiên bản formatter, cấu hình hoặc file được include | Pin phiên bản, commit cấu hình và chạy cùng lệnh check |
| CI tự sửa file nhưng merge request không đổi | Pipeline dùng chế độ write thay vì check | Dùng `--check`/`--dry-run`; sửa ở máy phát triển rồi commit |
| Linter báo quá nhiều cảnh báo cũ | Quy tắc mới bật trên toàn bộ repository | Thiết lập baseline, xử lý theo mức độ và chặn phát sinh mới trước |
| Static analysis có false positive | Rule không hiểu ngữ cảnh hoặc thiếu thông tin luồng dữ liệu | Xác minh finding, suppression có lý do và phạm vi hẹp |
| Pipeline xanh dù quality job có lỗi | Job dùng `allow_failure: true` hoặc không xuất hiện trong pipeline | Kiểm tra `allow_failure`, `rules`, `workflow: rules` và required status checks |
| Kết quả scan thay đổi dù mã không đổi | Phiên bản công cụ hoặc rule pack thay đổi | Pin image, CLI và rule set đã phê duyệt |
| Job chất lượng quá chậm | Cài dependency lặp lại, scan sâu trên mọi commit | Dùng cache/image CI, chia scan nhanh và scan sâu, chạy song song |
| Báo cáo không xuất hiện trong GitLab | Sai đường dẫn hoặc output không đúng schema | Kiểm tra file được tạo và loại report GitLab hỗ trợ |

## 12. Tình huống tự kiểm tra

**Tình huống 1:** Job chạy `prettier --write` trong CI và kết thúc thành công, nhưng merge request vẫn chứa file chưa được format. Vì sao?

**Trả lời:** Formatter đã sửa workspace tạm của Runner nhưng không tự commit thay đổi về repository. Dùng `prettier --check` trong CI để báo lỗi; người phát triển chạy `--write` tại máy của mình rồi commit kết quả.

**Tình huống 2:** Format check và lint đều thành công. Có thể kết luận ứng dụng không có lỗi logic không?

**Trả lời:** Không. Format check chỉ xác minh cách trình bày; lint kiểm tra tập quy tắc mã nguồn. Cần unit test, integration test và các kiểm tra nghiệp vụ phù hợp để xác minh hành vi ứng dụng.

**Tình huống 3:** Một repository cũ có hàng trăm finding từ static analysis. Nhóm muốn áp dụng quality gate ngay mà không chặn toàn bộ thay đổi. Nên làm gì?

**Trả lời:** Tạo baseline, phân loại phát hiện hiện có và đặt gate tập trung vào lỗi nghiêm trọng mới phát sinh. Xử lý nợ kỹ thuật cũ theo backlog, sau đó nâng dần ngưỡng kiểm soát.

**Tình huống 4:** Job `static_analysis` được cấu hình `allow_failure: true`. Pipeline xanh dù công cụ báo lỗi. Quality gate có đang chặn merge không?

**Trả lời:** Không. `allow_failure: true` cho phép pipeline tiếp tục khi job thất bại. Nếu đây là kiểm tra bắt buộc, cần bỏ cấu hình này hoặc đặt chính sách tương ứng để job thất bại làm pipeline thất bại.

**Tình huống 5:** Một nhóm dùng Semgrep với bộ rule tự cập nhật từ registry. Số lượng finding thay đổi dù commit không đổi. Cách cải thiện tính tái lập là gì?

**Trả lời:** Pin phiên bản công cụ và cố định rule pack/cấu hình đã được review. Điều này giúp phân biệt thay đổi mã nguồn với thay đổi trong bộ quy tắc phân tích.

## Kết luận

Format check bảo đảm cách trình bày nhất quán, lint kiểm tra quy tắc mã nguồn và static analysis tìm lỗi tiềm ẩn hoặc mẫu rủi ro mà không cần chạy ứng dụng. Đưa các kiểm tra vào stage `quality` giúp GitLab phản hồi sớm và áp dụng quality gate trước khi merge hoặc phát hành. Hãy dùng chế độ check trong CI, pin phiên bản công cụ, quản lý baseline và false positive có trách nhiệm, đồng thời kết hợp với kiểm thử tự động để đánh giá cả chất lượng mã lẫn hành vi của ứng dụng.
