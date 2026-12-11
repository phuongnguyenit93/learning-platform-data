# Quản lý runner không tin cậy và thông tin bí mật trên pull request

Một pull request (PR) có thể chứa mã nguồn, test, script build, cấu hình pipeline và cả dependency do người gửi thay đổi. Khi CI chạy những nội dung đó, runner đang thực thi mã chưa được tin cậy hoàn toàn. Nếu job đồng thời có quyền truy cập token ghi repository, API key, cloud credential hoặc máy runner dùng chung, một thay đổi nhỏ trong PR có thể trở thành đường truy cập vào tài nguyên ngoài phạm vi kiểm thử.

Bài học này thuộc phạm vi **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**: tổ chức và vận hành các đợt kiểm thử, chuẩn bị môi trường, thực thi test, thu thập bằng chứng, phân tích thất bại và duy trì CI/CD có thể tái lập, truy vết. Mục tiêu là thiết kế ranh giới tin cậy rõ ràng giữa mã PR, runner, workflow, artifact và thông tin bí mật để kiểm thử tự động không vô tình trao quyền production cho mã chưa được duyệt.

Sau bài học, người vận hành có thể:

- Nhận diện những thành phần của PR có thể thực thi mã hoặc tác động đến pipeline.
- Phân biệt job xử lý mã không tin cậy với job có quyền truy cập tài nguyên nhạy cảm.
- Chọn runner, token và quyền truy cập theo nguyên tắc tối thiểu.
- Tách kiểm thử PR khỏi build, ký và triển khai có sử dụng secret.
- Bảo vệ artifact, cache, log và dữ liệu đầu vào khỏi bị lợi dụng để vượt ranh giới tin cậy.
- Điều tra và xử lý khi runner hoặc thông tin bí mật có dấu hiệu bị lộ.

## 1. Xác định ranh giới tin cậy trong CI

CI không chỉ chạy lệnh test. Một job có thể đọc repository, cài dependency, chạy script từ mã nguồn, tải action hoặc plugin, kết nối dịch vụ, ghi artifact và sử dụng token do nền tảng cấp. Mỗi thành phần có thể ảnh hưởng đến thành phần kế tiếp.

Các thành phần cần xem xét:

| Thành phần | Vì sao cần coi là ranh giới bảo mật |
| --- | --- |
| Mã và cấu hình trong PR | Người gửi có thể thay đổi source, test, script, workflow, file cấu hình build hoặc dependency. |
| Workflow và action | Workflow quyết định lệnh nào chạy, runner nào được dùng và quyền nào được cấp; action bên thứ ba cũng thực thi mã. |
| Runner | Mã chạy trong job có thể đọc file, biến môi trường, tiến trình và tài nguyên mà tài khoản runner được phép truy cập. |
| Token và secret | Token repository, cloud credential, signing key và API key có thể mở quyền đọc, ghi hoặc triển khai. |
| Artifact và cache | Dữ liệu do job tạo có thể được job khác tải về; nội dung không tin cậy có thể bị dùng để thay đổi đầu ra hoặc luồng xử lý. |
| Log và báo cáo | Output có thể vô tình chứa token, dữ liệu người dùng hoặc thông tin hạ tầng. |
| Dịch vụ phụ thuộc | Registry, package manager, container registry, cloud API và hệ thống test có thể nhận kết nối hoặc thông tin xác thực từ runner. |

Không nên đánh giá độ tin cậy chỉ theo danh tính người mở PR. PR từ fork, PR từ nhánh nội bộ, bản cập nhật dependency và thay đổi workflow đều có thể chứa nội dung chưa được kiểm tra. Ngay cả người đóng góp quen thuộc cũng có thể vô tình đưa script hoặc dependency nguy hiểm vào thay đổi.

Một nguyên tắc vận hành hữu ích là: **job nào thực thi mã do PR kiểm soát thì phải được xem như job có thể bị điều khiển bởi người gửi PR**. Từ nguyên tắc này, hãy xác định trước job đó có thể đọc gì, ghi gì, kết nối tới đâu và tồn tại trên máy runner bao lâu.

## 2. Những đường rò rỉ thường gặp

Thông tin bí mật có thể bị lộ trực tiếp hoặc thông qua một bước trung gian:

- Script test đọc biến môi trường rồi ghi giá trị ra stdout, file report hoặc exception.
- Dependency hoặc action bị xâm phạm đọc token trong môi trường của job.
- PR sửa workflow để thêm bước gửi file cấu hình hoặc biến môi trường đến endpoint bên ngoài.
- Job chạy trên self-hosted runner có thể đọc workspace, cache, file tạm hoặc credential còn sót từ job trước.
- Token có quyền ghi repository bị sử dụng để sửa branch, tạo release hoặc thay đổi workflow.
- Artifact do PR tạo được một job có quyền cao tải xuống rồi giải nén, thực thi hoặc đưa vào quy trình phát hành.
- Cache dùng chung bị đầu độc, khiến job tin cậy khôi phục file hoặc binary do job không tin cậy tạo ra.
- Nội dung PR như tiêu đề, tên nhánh, comment hoặc tên file được chèn trực tiếp vào shell command và tạo ra command injection.

Không chỉ secret dạng chuỗi mới nhạy cảm. Metadata của cloud, socket Docker, credential helper, file cấu hình CLI, token phiên, chứng thư ký và quyền truy cập mạng nội bộ cũng có thể cho phép job vượt khỏi mục đích test.

## 3. Phân loại sự kiện và mức quyền của workflow

Nền tảng CI thường có nhiều loại sự kiện kích hoạt workflow. Cần hiểu rõ workflow chạy trong ngữ cảnh nào, mã nào được checkout, token nào được cấp và secret nào có thể truy cập.

Với GitHub Actions, có thể dùng các quy tắc tham khảo sau; nền tảng khác cần đối chiếu cơ chế tương đương:

| Ngữ cảnh | Đặc điểm và rủi ro | Cách xử lý |
| --- | --- | --- |
| `pull_request` | Phù hợp cho kiểm tra PR; PR từ fork thường không nhận repository secrets và token bị giới hạn theo chính sách nền tảng. PR cùng repository vẫn cần được coi là mã chưa tin cậy. | Dùng runner cô lập, quyền token chỉ đọc tối thiểu, không cấp secret triển khai hoặc cloud. |
| `push` lên nhánh được bảo vệ | Có thể đại diện cho mã đã qua review và merge theo quy trình của tổ chức. | Chỉ cấp quyền cần cho build hoặc phát hành; bảo đảm nhánh có review và required checks. |
| `pull_request_target` | Workflow chạy trong ngữ cảnh của repository đích và có thể có quyền/secret cao hơn workflow PR thông thường. | Tránh checkout hoặc thực thi mã, script, action hay artifact do PR kiểm soát trong job có quyền cao. Chỉ dùng cho tác vụ metadata được thiết kế an toàn. |
| `workflow_run` | Workflow tiếp theo có thể chạy với quyền của repository đích và nhận artifact từ workflow trước. | Coi artifact nguồn là dữ liệu không tin cậy; không thực thi nội dung hoặc script lấy từ artifact PR trong ngữ cảnh đặc quyền. |
| Tag/release/deployment | Có thể truy cập signing key, registry hoặc cloud credential. | Chỉ kích hoạt từ ref được bảo vệ, áp dụng phê duyệt môi trường và ràng buộc danh tính của credential. |

Điểm đặc biệt cần nhớ về `pull_request_target`: workflow có thể lấy cấu hình và quyền từ nhánh đích. Nếu workflow đó checkout commit PR rồi chạy `npm test`, `make`, script build hoặc action do PR thay đổi, mã chưa được tin cậy sẽ chạy trong ngữ cảnh đặc quyền. Việc chỉ đổi tên job hoặc thêm bước xác nhận không làm ranh giới này an toàn. Nếu cần xử lý metadata PR, không checkout mã PR, không chạy script từ PR và không tải artifact PR để thực thi.

`workflow_run` cũng cần được xem xét kỹ. Artifact từ workflow không tin cậy có thể chứa file được đặt tên giả, đường dẫn bất thường, script hoặc nội dung được thiết kế để gây hại khi giải nén và xử lý. Nếu workflow có quyền cao phải đọc artifact, hãy xác thực nguồn, định dạng, kích thước và đường dẫn; xử lý như dữ liệu thuần, không thực thi và không đưa vào shell.

## 4. Thiết kế runner cho mã không tin cậy

Runner là nơi mã PR thực sự được thực thi. Quyền và trạng thái tồn tại của runner quyết định mức độ ảnh hưởng nếu job bị kiểm soát.

### Runner dùng một lần

Ưu tiên runner được cấp mới cho từng job và bị hủy sau khi hoàn tất. Với runner tự quản lý, có thể dùng máy ảo hoặc môi trường cô lập được tạo từ image chuẩn, không chứa credential dùng chung, rồi xóa toàn bộ sau một job. Reset workspace đơn thuần chưa đủ nếu tiến trình, file hệ thống, cache, container, tài khoản hoặc ổ đĩa còn tồn tại.

### Self-hosted runner

Self-hosted runner có thể cần thiết để kiểm thử phần cứng, mạng nội bộ hoặc hệ thống đặc thù, nhưng không nên nhận PR không tin cậy nếu runner có quyền truy cập tài nguyên nội bộ. Mã PR có thể cố đọc file trên máy, truy cập daemon Docker, dò mạng nội bộ, để lại tiến trình nền hoặc sửa môi trường cho job tiếp theo.

Nếu buộc phải chạy PR trên hạ tầng tự quản lý, cần có các điều kiện tối thiểu:

- Pool runner riêng cho workload không tin cậy, tách khỏi runner triển khai và runner nội bộ đặc quyền.
- Máy hoặc VM dùng một lần, được tái tạo từ image chuẩn và hủy sau mỗi job.
- Không gắn thư mục host, socket Docker, credential store hoặc volume chứa dữ liệu nhạy cảm vào job.
- Tài khoản hệ điều hành không có quyền quản trị và không truy cập được tài nguyên ngoài nhu cầu test.
- Hạn chế egress mạng; chỉ cho phép registry, dịch vụ test và endpoint cần thiết.
- Không dùng chung workspace, cache, home directory hoặc daemon giữa job không tin cậy và job tin cậy.
- Giới hạn CPU, bộ nhớ, dung lượng đĩa, thời gian chạy và số tiến trình để giảm tác động từ job lỗi hoặc cố ý tiêu thụ tài nguyên.
- Ghi log vận hành và thu hồi runner khi phát hiện sai lệch image hoặc hành vi bất thường.

Không đặt label của runner đặc quyền trong phạm vi mà PR có thể tự chọn. Việc chọn runner phải do workflow tin cậy ở nhánh được bảo vệ kiểm soát; nếu workflow từ PR có thể yêu cầu một runner nội bộ, kẻ gửi PR có thể biến CI thành đường vào mạng doanh nghiệp.

### Container không tự động tạo ranh giới an toàn

Chạy job trong container giúp chuẩn hóa môi trường, nhưng container chia sẻ kernel với host và có thể được cấu hình với quyền quá rộng. Tránh `privileged`, mount thư mục nhạy cảm, Docker socket, host PID/network và quyền ghi vào vùng hệ thống. Khi mức rủi ro cao, dùng VM hoặc sandbox có ranh giới mạnh hơn thay vì chỉ dựa vào container thông thường.

## 5. Cấp token và secret theo nguyên tắc tối thiểu

Job kiểm thử PR thông thường không cần quyền triển khai. Hãy mặc định không có secret, sau đó chỉ cấp quyền đọc cần thiết để checkout mã hoặc tải dependency.

Các nguyên tắc chính:

1. **Không đưa deployment secret vào job chạy mã PR.** Tách build/test PR khỏi job phát hành hoặc triển khai.
2. **Giới hạn quyền token.** Khai báo quyền cụ thể ở mức workflow và job; chỉ bật quyền ghi khi có nhu cầu đã được xác định và job chạy trong ngữ cảnh tin cậy.
3. **Dùng credential ngắn hạn.** Ưu tiên token có thời hạn ngắn, scope hẹp và có thể thu hồi; tránh credential tĩnh dùng chung lâu dài.
4. **Tách secret theo môi trường.** Credential của test, staging và production phải khác nhau; job test không có quyền đọc secret production.
5. **Không truyền secret qua command line hoặc URL.** Một số hệ thống ghi lại tham số tiến trình, log lệnh hoặc URL trong báo cáo. Dùng secret store và cơ chế truyền được nền tảng hỗ trợ.
6. **Không in toàn bộ môi trường.** Tránh `env`, `printenv`, bật debug trace không cần thiết hoặc ghi request header chứa authorization vào log.
7. **Luân chuyển và thu hồi.** Khi secret có khả năng bị lộ, thu hồi hoặc xoay vòng ngay theo quy trình ứng phó; việc xóa dòng log không thu hồi credential đã bị sao chép.

Che giá trị trong log chỉ là lớp giảm rủi ro. Masking có thể không nhận diện được secret đã encode, cắt đoạn, biến đổi hoặc ghép vào chuỗi khác. Cần ngăn secret xuất hiện trong job và artifact ngay từ thiết kế.

### Token repository

Với GitHub Actions, có thể đặt quyền mặc định rỗng rồi cấp `contents: read` cho job kiểm tra PR. Không cấp `contents: write`, `pull-requests: write`, quyền phát hành hoặc quyền quản trị nếu job không cần. Cần kiểm tra thêm thiết lập quyền mặc định ở repository/organization vì cấu hình nền tảng có thể ảnh hưởng quyền thực tế.

Ví dụ workflow kiểm tra PR ở mức minh họa:

```yaml
name: Pull request validation

on:
  pull_request:

permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      # Pin action vào full commit SHA đã được kiểm tra.
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Install dependencies
        run: npm ci
      - name: Run tests
        run: npm test
```

`<FULL_COMMIT_SHA>` là chỗ giữ chỗ cần thay bằng commit SHA đầy đủ đã xác minh của action trước khi dùng. Workflow mẫu không khai báo secret, không cấp quyền ghi và chỉ dùng runner được nền tảng quản lý. Với repository thực tế, cần kiểm tra cả quyền mặc định, chính sách fork, quyền truy cập artifact và cấu hình runner. Các script cài dependency và test vẫn là mã không tin cậy; vì vậy job phải chạy trong môi trường cô lập.

### Credential cho cloud và dịch vụ bên ngoài

Nếu cần credential cloud, ưu tiên cơ chế định danh workload như OIDC để đổi token ngắn hạn thay vì lưu access key dài hạn. Tuy nhiên, OIDC không tự động an toàn: job có thể yêu cầu token nếu workflow và trust policy cho phép. Ràng buộc phía cloud cần kiểm tra repository, nhánh hoặc tag, sự kiện, workflow, audience và environment được phê duyệt. Không cho job PR từ fork hoặc ref không tin cậy nhận vai trò triển khai.

## 6. Tách kiểm thử PR khỏi công việc đặc quyền

Một thiết kế phổ biến là chia pipeline thành hai miền:

- **Miền PR:** checkout mã PR, cài dependency, chạy lint/test và tạo báo cáo. Dùng runner dùng một lần, token chỉ đọc, không có deployment secret và không truy cập tài nguyên production.
- **Miền tin cậy:** chạy sau khi thay đổi đã được review và merge vào nhánh được bảo vệ, hoặc sau khi phát hành được phê duyệt. Miền này mới có thể ký artifact, xuất bản package hoặc triển khai, với quyền và credential giới hạn theo môi trường.

Ví dụ mô tả luồng:

```mermaid
flowchart TD
    A[Pull request] --> B[Job PR không có secret]
    B --> C[Runner dùng một lần, token chỉ đọc]
    C --> D[Lint và test]
    D --> E[Required checks và review]
    E --> F[Merge vào nhánh được bảo vệ]
    F --> G[Build từ commit đã tin cậy]
    G --> H[Phê duyệt môi trường]
    H --> I[Job triển khai có credential ngắn hạn]
```

Không chuyển nguyên trạng mọi đầu ra từ miền PR sang miền tin cậy rồi mặc nhiên xem chúng là an toàn. Nếu cần dùng artifact để tiết kiệm thời gian, hãy xác minh nguồn gốc và tính toàn vẹn, giới hạn định dạng, kiểm tra đường dẫn, rồi xử lý như dữ liệu. Với artifact có ảnh hưởng đến phát hành, cách đáng tin cậy hơn thường là build lại từ commit đã được merge trong workflow tin cậy.

Job triển khai cần có điều kiện chạy rõ ràng, chẳng hạn chỉ chạy trên push vào nhánh chính đã được bảo vệ hoặc tag release được bảo vệ. Cấu hình môi trường production nên yêu cầu reviewer độc lập, giới hạn nhánh được phép triển khai và lưu lại audit log. Không để một PR tự sửa điều kiện để cấp cho chính nó secret hoặc quyền triển khai.

## 7. Bảo vệ workflow khỏi injection và thay đổi không được duyệt

Nội dung PR và metadata sự kiện đều là đầu vào không tin cậy. Không chèn trực tiếp tiêu đề PR, tên nhánh, comment, tên file hoặc giá trị do người dùng kiểm soát vào shell command.

Ví dụ không an toàn:

```yaml
- name: Show pull request title
  run: echo "${{ github.event.pull_request.title }}"
```

Nếu tiêu đề chứa cú pháp shell, phần nội suy có thể làm thay đổi lệnh được thực thi. Cách an toàn hơn là chuyển giá trị qua biến môi trường rồi dùng trích dẫn shell phù hợp:

```yaml
- name: Show pull request title
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
```

Biến môi trường giúp tránh nội suy trực tiếp vào mã shell, nhưng vẫn cần xử lý dữ liệu đúng ngữ cảnh nếu đưa vào SQL, HTML, biểu thức, đường dẫn hoặc công cụ khác. Không dùng `eval` hoặc ghép chuỗi để tạo lệnh từ dữ liệu PR.

Các biện pháp bảo vệ workflow khác:

- Bắt buộc review thay đổi trong `.github/workflows/`, script build, file dependency và cấu hình runner bằng CODEOWNERS hoặc quy trình tương đương.
- Bảo vệ nhánh chính, yêu cầu review độc lập và required checks; ngăn force push hoặc bỏ qua quy tắc bảo vệ ngoài quy trình được phép.
- Pin action bên thứ ba vào full commit SHA; rà soát nhà cung cấp, quyền action yêu cầu và thay đổi phiên bản.
- Khóa phiên bản dependency, kiểm tra lockfile và nguồn package; hạn chế script cài đặt từ nguồn không xác định.
- Không tải và chạy script từ URL động trong job có quyền cao.
- Không cho phép PR thay đổi cấu hình để chuyển job sang runner đặc quyền hoặc mở rộng permissions.

## 8. Bảo vệ artifact, cache và log

### Artifact

Artifact do PR tạo ra phải được coi là nội dung không tin cậy, kể cả khi CI báo thành công. Trước khi một job khác sử dụng artifact:

- Xác thực `run_id`, repository, commit và workflow tạo ra artifact.
- Kiểm tra loại file, kích thước, tên và đường dẫn; ngăn path traversal hoặc ghi đè file ngoài thư mục đích khi giải nén.
- Không chạy script, binary, plugin hoặc macro từ artifact PR trong job đặc quyền.
- Không dùng artifact PR làm package phát hành mà không có bước build và xác minh trong miền tin cậy.
- Giới hạn thời gian lưu và quyền tải xuống; không đưa secret hoặc dữ liệu người dùng vào artifact.

### Cache

Cache có thể làm tăng tốc độ build nhưng cũng là kênh truyền dữ liệu giữa các lần chạy. Tách cache key và phạm vi truy cập theo mức tin cậy, branch và nền tảng. Không cho job không tin cậy ghi vào cache mà job triển khai hoặc job phát hành sẽ tin cậy khôi phục. Không lưu `.env`, credential, thư mục home, token, file cấu hình CLI hoặc dữ liệu nhạy cảm trong cache.

Cache key nên gắn với lockfile, phiên bản runtime, hệ điều hành và phạm vi workflow cần thiết. Khi nghi ngờ cache bị đầu độc, vô hiệu hóa hoặc xóa cache liên quan theo quy trình, sau đó tạo lại từ nguồn đã xác minh.

### Log và báo cáo

Log nên ghi đủ để tái hiện lỗi nhưng không ghi credential. Không bật debug toàn cục nếu chưa đánh giá tác động; lọc authorization header, cookie, query string nhạy cảm và dữ liệu người dùng. Screenshot, video, trace và report cũng cần quyền truy cập và thời hạn lưu phù hợp. Trước khi đính kèm bằng chứng vào defect, kiểm tra xem nội dung có chứa secret, thông tin cá nhân hoặc dữ liệu production hay không.

## 9. Quy trình vận hành và kiểm tra định kỳ

Một quy trình triển khai có thể bắt đầu bằng các bước sau:

1. **Lập danh mục tài nguyên.** Liệt kê workflow, loại sự kiện, runner pool, token, secret, artifact, cache và endpoint mà mỗi job có thể truy cập.
2. **Phân loại job.** Gắn nhãn job chạy mã PR là không tin cậy; phân biệt với job chạy sau merge, ký, phát hành hoặc triển khai.
3. **Thiết lập quyền tối thiểu.** Mặc định không có secret và không có quyền ghi; chỉ cấp quyền bổ sung cho job tin cậy có mục đích cụ thể.
4. **Cô lập runner.** Dùng runner dùng một lần cho PR; không chia sẻ host, cache hoặc credential với job đặc quyền.
5. **Rà soát workflow và action.** Kiểm tra sự kiện kích hoạt, ref được checkout, action bên thứ ba, biểu thức shell và mọi bước tải hoặc thực thi nội dung bên ngoài.
6. **Bảo vệ luồng artifact.** Xác thực nguồn, kiểm tra nội dung và ngăn artifact PR được thực thi trong job có quyền cao.
7. **Kiểm thử ranh giới.** Dùng PR mô phỏng dữ liệu đầu vào bất thường để xác minh job không đọc được secret, không ghi được repository và không truy cập runner nội bộ.
8. **Theo dõi và rà soát.** Kiểm tra quyền thực tế, runner reuse, thời hạn secret, thay đổi workflow và log truy cập theo lịch.

Các chỉ số vận hành có thể theo dõi gồm số job PR chạy trên self-hosted runner, số job có secret hoặc quyền ghi, số lần runner không được hủy sau job, phát hiện secret trong log/artifact, số action chưa pin SHA, và số cache dùng chung giữa job tin cậy và không tin cậy. Mỗi cảnh báo cần có chủ sở hữu, mức độ ưu tiên và thời hạn xử lý.

## 10. Ứng phó khi runner hoặc secret có dấu hiệu bị xâm phạm

Khi phát hiện secret trong log, job có hành vi bất thường hoặc runner có dấu hiệu bị kiểm soát, hãy kích hoạt quy trình ứng phó bảo mật của tổ chức:

1. Dừng hoặc cô lập job/runner bị ảnh hưởng; ngăn runner nhận job mới.
2. Thu hồi hoặc xoay vòng token, API key, cloud credential và signing material có thể đã bị truy cập. Ưu tiên credential có quyền ghi hoặc quyền production.
3. Bảo toàn log và thông tin điều tra theo hướng dẫn của đội bảo mật; không tiếp tục chia sẻ secret trong ticket hoặc chat.
4. Xác định phạm vi: repository, workflow, runner, artifact, cache, package, cloud account và môi trường nào có thể bị ảnh hưởng.
5. Kiểm tra thay đổi ngoài dự kiến trong branch, release, workflow, runner image, tài khoản và audit log.
6. Tạo lại runner từ image sạch, vô hiệu hóa cache/artifact đáng ngờ và xác minh luồng CI an toàn trước khi bật lại.
7. Ghi nhận nguyên nhân gốc, thời gian phơi lộ, credential đã thu hồi và biện pháp ngăn tái diễn.

Không chỉ xóa secret khỏi log hoặc sửa workflow rồi tiếp tục chạy. Credential đã xuất hiện trong output có thể đã được sao chép; phải đánh giá và thu hồi theo phạm vi có thể truy cập. Nếu chưa xác định được runner đã bị làm sạch, không tái sử dụng nó cho job tin cậy.

## 11. Checklist trước khi bật CI cho pull request

- [ ] Mọi mã, test, script và dependency do PR kiểm soát được xem là không tin cậy.
- [ ] Job PR chạy trên runner dùng một lần hoặc runner cô lập chuyên biệt.
- [ ] Job PR không nhận deployment secret, signing key hoặc credential production.
- [ ] Token repository có quyền tối thiểu, thường chỉ đọc nội dung cần thiết.
- [ ] Không có luồng `pull_request_target` hoặc `workflow_run` thực thi mã/artifact do PR kiểm soát trong ngữ cảnh đặc quyền.
- [ ] Runner PR không truy cập socket Docker, host volume, mạng nội bộ hoặc credential của job khác.
- [ ] Workflow không nội suy trực tiếp dữ liệu PR vào shell command.
- [ ] Action bên thứ ba được kiểm tra và pin vào full commit SHA.
- [ ] Artifact và cache được tách theo mức tin cậy, xác minh nguồn và không chứa secret.
- [ ] Log, report, screenshot và trace đã được kiểm tra trước khi chia sẻ.
- [ ] Thay đổi workflow và runner cần review phù hợp; nhánh phát hành có bảo vệ.
- [ ] Có quy trình thu hồi secret, cô lập runner và điều tra khi có sự cố.

Khi runner, workflow và credential được thiết kế theo ranh giới tin cậy, CI có thể kiểm tra PR thường xuyên mà không trao quyền triển khai cho mã chưa được duyệt. Việc giữ riêng kết quả test, artifact và bằng chứng theo từng run cũng giúp điều tra lỗi và tái lập kết quả mà không làm suy yếu bảo mật của pipeline.
